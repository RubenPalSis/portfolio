"""Generate the printable CV directly from the shared portfolio content."""

import re
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urljoin
from xml.sax.saxutils import escape, quoteattr

from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
)

PORTFOLIO_URL = "https://rubenpalsis.github.io/portfolio/"

WIDTH, HEIGHT = A4
SIDE_WIDTH = 198
SIDE_MARGIN = 19
MAIN_X = SIDE_WIDTH + 21
MAIN_RIGHT = 22
MAIN_WIDTH = WIDTH - MAIN_X - MAIN_RIGHT
TOP = 29
BOTTOM = 26
NEXT_LEFT_WIDTH = 242
NEXT_GUTTER = 28
NEXT_RIGHT_X = TOP + NEXT_LEFT_WIDTH + NEXT_GUTTER
NEXT_RIGHT_WIDTH = WIDTH - NEXT_RIGHT_X - TOP
NARROWEST_WIDTH = min(MAIN_WIDTH, NEXT_LEFT_WIDTH, NEXT_RIGHT_WIDTH)

PAPER = colors.white
DARK = colors.HexColor("#171a19")
INK = colors.HexColor("#212624")
MUTED = colors.HexColor("#405650")
ACCENT = colors.HexColor("#627f76")
RULE = colors.HexColor("#c1d3cb")
WHITE = colors.HexColor("#fffefd")
LIGHT = colors.HexColor("#c9dcd4")
DEEP = colors.HexColor("#1a3b32")

AWARD_SECTIONS = {"reconocimientos", "premios"}
SIDEBAR_SECTIONS = AWARD_SECTIONS | {"proyectos", "certificaciones", "movilidad"}


def _cv_experience(section):
    items = section["items"]
    titles = {item["title"] for item in items}
    teams = section.get("cv_coaching", ())
    grouped = {team["title"] for team in teams if "title" in team}
    labels = [team["label"] for team in teams if "title" not in team or team["title"] in titles]
    result = []
    for item in items:
        if item["title"] in grouped:
            continue
        if summary := item.get("cv_summary"):
            item = {**item, "description": summary, "details": []}
        result.append(item)
    if labels:
        result.append({
            "title": "Entrenador de baloncesto", "description": "Equipos:",
            "details": labels, "inline_date": section.get("cv_coaching_since"),
        })
    return {**section, "items": result}


def _cv_sections(sections):
    visible, certifications, training = [], [], []
    for section in sections:
        section_id = section["id"]
        if (not section["items"] and section_id != "formacion") or section_id.split("-", 1)[0] == "habilidades":
            continue
        if section_id == "experiencia":
            visible.append(_cv_experience(section))
        elif section_id in AWARD_SECTIONS:
            # Drop URL sources as well as descriptions (no image-link fallback).
            fields = ("title", "subtitle", "date", "details", "technologies")
            visible.append({**section, "items": [
                {key: item[key] for key in fields if key in item}
                for item in section["items"]
            ]})
        elif section_id == "formacion":
            visible.append({**section, "items": [
                {key: value for key, value in item.items() if key not in {"links", "images"}}
                for item in section["items"]
            ]})
        elif section_id in {"proyectos", "cursos"}:
            items = []
            for item in section["items"]:
                if section_id == "cursos" and not (item.get("cv_featured") or item.get("cv_certification")):
                    continue
                if section_id == "proyectos":
                    suffix = item.get("project_type")
                else:
                    year = re.search(r"\b[0-9]{4}$", item.get("date", ""))
                    suffix = year.group() if year else item.get("date")
                    provider = item.get("subtitle", "").split(" · ", 1)[0]
                    suffix = " - ".join(filter(None, (provider, suffix)))
                destination = certifications if section_id == "cursos" and item.get("cv_certification") else items
                destination.append({
                    "title": item["title"], "links": item.get("links", ()) if section_id == "proyectos" else (),
                    "compact": True, "suffix": suffix,
                })
            if section_id == "cursos":
                training.extend(items)
            elif items:
                visible.append({**section, "items": items})
        else:
            visible.append(section)
    if training:
        education = next((section for section in visible if section["id"] == "formacion"), None)
        if education is None:
            visible.append({"id": "formacion", "title": "Formación", "items": training})
        else:
            education["items"].extend(training)
    # Keep the CV sidebar order independent of the web navigation.
    if certifications:
        visible.append({"id": "certificaciones", "title": "Certificaciones", "items": certifications})
    sidebar_order = {"proyectos": 1, "certificaciones": 2}
    return sorted(
        (section for section in visible if section["items"]),
        key=lambda section: sidebar_order.get(section["id"], 0),
    )


def _register_fonts():
    # Static instances of the original CV's two typeface families, shipped
    # under the OFL so local and Pages builds use identical font metrics.
    fonts = Path(__file__).resolve().parents[1] / "assets/fonts"
    for alias, filename in (
        ("CVSans", "Montserrat-Regular.ttf"),
        ("CVSansBold", "Montserrat-Semibold.ttf"),
        ("CVDisplay", "Antonio-Bold.ttf"),
    ):
        if alias not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(alias, str(fonts / filename)))
    pdfmetrics.registerFontFamily(
        "CVSans", normal="CVSans", bold="CVSansBold",
        italic="CVSans", boldItalic="CVSansBold",
    )


def _typography(dark=False):
    ink, heading, meta, link = (
        (WHITE, WHITE, LIGHT, LIGHT) if dark
        else (INK, DEEP, MUTED, colors.HexColor("#225b4b"))
    )
    common = dict(fontName="CVSans", textColor=ink, fontSize=9.6, leading=11.6)
    body = ParagraphStyle("Body", **common, spaceAfter=2.2, allowWidows=0, allowOrphans=0)
    return {
        "heading": ParagraphStyle(
            "Section", parent=body, fontName="CVDisplay", textColor=heading,
            fontSize=18.5, leading=22.5, spaceBefore=8, spaceAfter=5,
            keepWithNext=True,
        ),
        "subheading": ParagraphStyle(
            "Subsection", parent=body, fontName="CVDisplay", textColor=heading,
            fontSize=14.5, leading=18, spaceBefore=7, spaceAfter=3.5,
            keepWithNext=True,
        ),
        "title": ParagraphStyle(
            "Entry", parent=body, fontName="CVSansBold", textColor=heading,
            fontSize=10.5, leading=13.1, spaceBefore=3, spaceAfter=0.8,
            keepWithNext=True,
        ),
        "compact_title": ParagraphStyle(
            "CompactEntry", parent=body, fontName="CVSansBold", textColor=heading,
            fontSize=10.5, leading=13.1, spaceBefore=0.6, spaceAfter=0.4,
        ),
        "meta": ParagraphStyle(
            "Meta", parent=body, textColor=meta, spaceAfter=2.6,
            keepWithNext=True,
        ),
        "body": body,
        "bullet": ParagraphStyle(
            "Bullet", parent=body, leftIndent=9, bulletIndent=0, spaceAfter=1.5,
            bulletFontName="CVSans", bulletFontSize=9.6,
        ),
        "links": ParagraphStyle("Links", parent=body, textColor=link, spaceAfter=2.5),
        "header_role": ParagraphStyle(
            "HeaderRole", parent=body, fontName="CVSansBold", textColor=WHITE,
            fontSize=9.6, leading=12.4, spaceAfter=0,
        ),
    }


class _SectionHeading(Paragraph):
    def __init__(self, value, style, rule=RULE):
        super().__init__(escape(value.upper()), style)
        self.rule = rule

    def split(self, available_width, available_height):
        # A heading must stay on the same page as its first entry.
        return []

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(self.rule)
        # The bar sits under the type (as in the original CV), not in
        # its leading; every section keeps the same treatment.
        canvas.rect(-3, -1.5, min(self.width, 53), 4, stroke=0, fill=1)
        canvas.restoreState()
        super().draw()


def _p(value, style):
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def _anchor(item, use_value=False):
    label = item["label"]
    value = item.get("value", "")
    if use_value:
        caption = value or label
    else:
        caption = f"{label}: {value}" if value and label != value else label
    return '<link href={}><u>{}</u></link>'.format(
        quoteattr(urljoin(PORTFOLIO_URL, item["url"])),
        escape(caption),
    )


def _item_blocks(item, styles):
    if item.get("compact"):
        title = item["title"]
        link = next(iter(item.get("links", ())), None)
        caption = _anchor({"url": link["url"], "label": title}) if link else escape(title)
        kind = item.get("suffix")
        if kind:
            caption += f' <font name="CVSans" color="{styles["meta"].textColor.hexval()}">- {escape(kind)}</font>'
        block = Paragraph(caption, styles["compact_title"])
        block.keepWithNext = False
        return [block]
    if since := item.get("inline_date"):
        caption = f'{escape(item["title"])} <font name="CVSans" color="{styles["meta"].textColor.hexval()}">· {escape(since)}</font>'
        blocks = [Paragraph(caption, styles["title"])]
    else:
        blocks = [_p(item["title"], styles["title"])]
    meta = " | ".join(x for x in (item.get("subtitle"), item.get("date")) if x)
    if meta:
        blocks.append(_p(meta, styles["meta"]))
    if item.get("description"):
        blocks.append(_p(item["description"], styles["body"]))
    for point in item.get("details", ()):
        if point:
            blocks.append(Paragraph(escape(point), styles["bullet"], bulletText="•"))
    if item.get("technologies"):
        stack = ", ".join(item["technologies"])
        blocks.append(Paragraph(f"<b>Tecnologías:</b> {escape(stack)}", styles["body"]))
    if item.get("links"):
        blocks.append(Paragraph(" &nbsp;·&nbsp; ".join(map(_anchor, item["links"])), styles["links"]))
    # The portfolio prints screenshots in its gallery; the CV links a
    # screenshot when it is the only public demonstration of a project.
    elif item.get("images"):
        links = [
            _anchor({"url": picture["src"], "label": f"Captura {i}"})
            for i, picture in enumerate(item["images"], 1)
        ]
        blocks.append(Paragraph(" &nbsp;·&nbsp; ".join(links), styles["links"]))
    # Title-only and title + metadata entries may occur when editing JSON. Do
    # not chain such an entry to an unrelated next entry or section.
    blocks[-1].keepWithNext = False
    return blocks


def _stack_height(blocks, width):
    return sum(
        block.wrap(width, HEIGHT)[1] + block.getSpaceBefore() + block.getSpaceAfter()
        for block in blocks
    )


def _section_story(section, styles):
    caption = _SectionHeading(
        section["title"], styles["subheading" if section.get("parent") else "heading"],
    )
    if not section["items"]:
        return [caption]
    story = []
    for i, item in enumerate(section["items"]):
        blocks = _item_blocks(item, styles)
        if i == 0:
            # Put the heading *inside* the first entry's break group. For
            # long entries, its keepWithNext still links it to the title/body.
            blocks.insert(0, caption)
        if _stack_height(blocks, NARROWEST_WIDTH) < 230:
            story.append(KeepTogether(blocks))
        else:
            # Linking a long paragraph with keepWithNext would move the entire
            # entry to the next page even if its opening fits on this one.
            # Reserve room for headings and two body lines, then let subsequent
            # content use Platypus's natural paragraph/page breaks.
            opening_height = 0
            for block in blocks:
                height = block.wrap(NARROWEST_WIDTH, HEIGHT)[1]
                opening_height += block.getSpaceBefore() + block.getSpaceAfter()
                if block.style.name in {"Section", "Subsection", "Entry", "Meta"}:
                    opening_height += height
                else:
                    opening_height += min(height, block.style.leading * 2)
                    break
            for block in blocks:
                block.keepWithNext = False
            story.append(CondPageBreak(opening_height))
            story.extend(blocks)
    return story


def _sidebar_content(profile, sections, available_height, styles):
    """Keep complete sidebar groups; overflow continues in the main story."""
    contacts = []
    if profile.get("location") or profile.get("links"):
        contacts = [_SectionHeading("Contacto", styles["heading"], ACCENT)]
        for link in profile.get("links", ()):
            contacts.append(Paragraph(_anchor(link, use_value=True), styles["links"]))
        if profile.get("location"):
            contacts.append(_p(profile["location"], styles["body"]))

    side = []
    remaining = []
    contact_story = []
    if _stack_height(contacts, SIDE_WIDTH - SIDE_MARGIN * 2) <= available_height:
        side.extend(contacts)
    else:
        # Pathological imported data must not clip or make contact info repeat.
        normal = _typography()
        if contacts:
            contact_story = [_SectionHeading("Contacto", normal["heading"])]
            for link in profile.get("links", ()):
                contact_story.append(Paragraph(_anchor(link, use_value=True), normal["links"]))
            if profile.get("location"):
                contact_story.append(_p(profile["location"], normal["body"]))

    for section in sections:
        if section["id"] not in SIDEBAR_SECTIONS:
            remaining.append(section)
            continue
        group = [_SectionHeading(section["title"], styles["heading"], ACCENT)]
        for item in section["items"]:
            group.extend(_item_blocks(item, styles))
        candidate = [*side, *group]
        if _stack_height(candidate, SIDE_WIDTH - SIDE_MARGIN * 2) <= available_height:
            side = candidate
        else:
            # Use the remaining sidebar for complete entries, rather than
            # leaving a dead strip when just the last few cannot fit.
            heading = group[0]
            visible = [heading]
            for i, item in enumerate(section["items"]):
                new = [*visible, *_item_blocks(item, styles)]
                if _stack_height([*side, *new], SIDE_WIDTH - SIDE_MARGIN * 2) > available_height:
                    if i:
                        side.extend(visible)
                        remaining.append({**section, "items": section["items"][i:]})
                    else:
                        remaining.append(section)
                    break
                visible = new
    return side, remaining, contact_story


def _draw_stack(canvas, flowables, x, top, width):
    for block in flowables:
        height = block.wrapOn(canvas, width, HEIGHT)[1]
        top -= height + block.getSpaceBefore()
        block.drawOn(canvas, x, top)
        top -= block.getSpaceAfter()


def _photo(root, photo):
    path = root / unquote(photo["src"])
    with Image.open(path) as source:
        portrait = ImageOps.fit(
            ImageOps.exif_transpose(source).convert("RGBA"), (430, 430),
            method=Image.Resampling.LANCZOS, centering=(0.5, 1),
        )
        background = Image.new("RGB", portrait.size, "#ffffff")
        background.paste(portrait, mask=portrait.getchannel("A"))
        output = BytesIO()
        background.save(output, format="JPEG", quality=93)
    output.seek(0)
    return ImageReader(output)


def _hero_lines(name):
    parts = name.split(maxsplit=1)
    if not parts:
        raise ValueError("El perfil necesita un nombre para el CV.")
    return [line.upper() for line in parts]


def build_pdf(data, output, root):
    """Write all pages as vector text, with embedded fonts and actual links."""
    output, root = Path(output), Path(root)
    _register_fonts()
    profile = data["profile"]
    sections = _cv_sections(data.get("sections", ()))
    styles, sidebar_styles = _typography(), _typography(dark=True)
    photo = _photo(root, profile["photo"]) if profile.get("photo") else None
    photo_size = 137 if photo else 0
    side_top = HEIGHT - (22 + photo_size + 11 if photo else 31)
    side, main, contact_story = _sidebar_content(
        profile, sections, side_top - BOTTOM, sidebar_styles,
    )

    name_lines = _hero_lines(profile["name"])
    width_at_one = max(pdfmetrics.stringWidth(line, "CVDisplay", 1) for line in name_lines)
    name_size = min(39, MAIN_WIDTH / max(1, width_at_one))
    role = _p(profile["title"], styles["header_role"]) if profile.get("title") else None
    role_height = role.wrap(MAIN_WIDTH, HEIGHT)[1] if role is not None else 0
    hero_height = 22 + len(name_lines) * (name_size + 0.5) + (role_height + 3 if role else 0)

    def paint_first(canvas, _doc):
        canvas.setTitle(f'CV - {profile["name"]}')
        canvas.setAuthor(profile["name"])
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(DARK)
        canvas.rect(0, 0, SIDE_WIDTH, HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(ACCENT)
        canvas.rect(SIDE_WIDTH, HEIGHT - hero_height, WIDTH - SIDE_WIDTH, hero_height, stroke=0, fill=1)

        if photo is not None:
            center_x = SIDE_WIDTH / 2
            center_y = HEIGHT - 22 - photo_size / 2
            canvas.saveState()
            clip = canvas.beginPath()
            clip.circle(center_x, center_y, photo_size / 2)
            canvas.clipPath(clip, stroke=0, fill=0)
            canvas.drawImage(photo, center_x - photo_size / 2, center_y - photo_size / 2, photo_size, photo_size)
            canvas.restoreState()

        _draw_stack(canvas, side, SIDE_MARGIN, side_top, SIDE_WIDTH - 2 * SIDE_MARGIN)
        canvas.setFillColor(WHITE)
        canvas.setFont("CVDisplay", name_size)
        baseline = HEIGHT - 9 - name_size
        for line in name_lines:
            canvas.drawString(MAIN_X, baseline, line)
            baseline -= name_size + 0.5
        if role is not None:
            role.drawOn(canvas, MAIN_X, HEIGHT - hero_height + 7)

    first_column_height = HEIGHT - hero_height - 7 - BOTTOM
    full_width = WIDTH - 2 * TOP
    estimated_height = sum(
        _stack_height([
            _SectionHeading(section["title"], styles["heading"]),
            *(block for item in section["items"] for block in _item_blocks(item, styles)),
        ], MAIN_WIDTH)
        for section in main
    ) + _stack_height(contact_story, MAIN_WIDTH)
    if profile.get("summary"):
        estimated_height += _stack_height([
            _SectionHeading("Sobre mí", styles["heading"]), _p(profile["summary"], styles["body"]),
        ], MAIN_WIDTH)
    two_columns = estimated_height > first_column_height + (HEIGHT - TOP - BOTTOM) * 0.8

    def paint_next(canvas, doc):
        # Continue directly into the content: no second cover or contact.
        # The narrow margin band and fine gutter retain the first-page palette.
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(RULE)
        canvas.rect(0, 0, 8, HEIGHT, stroke=0, fill=1)
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.65)
        canvas.line(TOP, 22, WIDTH - TOP - 21, 22)
        if two_columns:
            canvas.line(NEXT_RIGHT_X - NEXT_GUTTER / 2, BOTTOM + 7, NEXT_RIGHT_X - NEXT_GUTTER / 2, HEIGHT - TOP)
        canvas.setFillColor(MUTED)
        canvas.setFont("CVSans", 8)
        canvas.drawRightString(WIDTH - TOP, 19, f"{doc.page:02d}")

    def frame(x, width, top):
        return Frame(
            x, BOTTOM, width, HEIGHT - top - BOTTOM,
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        )

    document = BaseDocTemplate(str(output), pagesize=A4, allowSplitting=1, invariant=1)
    document.addPageTemplates([
        PageTemplate(
            id="Inicio", frames=[frame(MAIN_X, MAIN_WIDTH, hero_height + 7)],
            onPage=paint_first, autoNextPageTemplate="Continuación",
        ),
        PageTemplate(
            id="Continuación", frames=[
                frame(TOP, NEXT_LEFT_WIDTH, TOP),
                frame(NEXT_RIGHT_X, NEXT_RIGHT_WIDTH, TOP),
            ] if two_columns else [frame(TOP, full_width, TOP)],
            onPage=paint_next,
        ),
    ])
    story = []
    if profile.get("summary"):
        story.append(_SectionHeading("Sobre mí", styles["heading"]))
        story.append(_p(profile["summary"], styles["body"]))
    for section in main:
        story.extend(_section_story(section, styles))
    story.extend(contact_story)
    if not story:
        # A profile with no optional body still needs its first page.
        story.append(Paragraph("&#160;", styles["body"]))
    document.build(story)
