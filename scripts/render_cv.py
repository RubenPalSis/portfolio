"""Generate the printable CV directly from the shared portfolio content."""

from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urljoin
from xml.sax.saxutils import escape, quoteattr

from PIL import Image, ImageOps
import reportlab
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
SIDE_WIDTH = 201
SIDE_MARGIN = 22
MAIN_X = SIDE_WIDTH + 24
MAIN_RIGHT = 27
MAIN_WIDTH = WIDTH - MAIN_X - MAIN_RIGHT
TOP = 38
BOTTOM = 35

PAPER = colors.HexColor("#fcfcfb")
DARK = colors.HexColor("#191c1e")
INK = colors.HexColor("#233036")
MUTED = colors.HexColor("#425a5e")
ACCENT = colors.HexColor("#a3bcba")
RULE = colors.HexColor("#c9dcd8")
WHITE = colors.HexColor("#f9fbfa")
LIGHT = colors.HexColor("#dce9e7")

SIDEBAR_SECTIONS = {
    "reconocimientos", "premios", "habilidades", "habilidades-tecnicas",
    "habilidades-personales", "habilidades-interpersonales", "movilidad",
}


def _register_fonts():
    # ReportLab includes these licensed TrueType fonts in its distribution:
    # CI and local generation therefore embed the same real, selectable text.
    fonts = Path(reportlab.__file__).parent / "fonts"
    for alias, filename in (
        ("CVSans", "Vera.ttf"), ("CVSansBold", "VeraBd.ttf")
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
        else (INK, colors.HexColor("#203f43"), MUTED, colors.HexColor("#246255"))
    )
    common = dict(fontName="CVSans", textColor=ink, fontSize=10.2, leading=13.2)
    body = ParagraphStyle("Body", **common, spaceAfter=2, allowWidows=0, allowOrphans=0)
    return {
        "heading": ParagraphStyle(
            "Section", parent=body, fontName="CVSansBold", textColor=heading,
            fontSize=14, leading=18, spaceBefore=10, spaceAfter=5,
            keepWithNext=True,
        ),
        "title": ParagraphStyle(
            "Entry", parent=body, fontName="CVSansBold", textColor=heading,
            fontSize=11.4, leading=15, spaceBefore=3, spaceAfter=1,
            keepWithNext=True,
        ),
        "meta": ParagraphStyle(
            "Meta", parent=body, textColor=meta, spaceAfter=2,
            keepWithNext=True,
        ),
        "body": body,
        "bullet": ParagraphStyle(
            "Bullet", parent=body, leftIndent=11, bulletIndent=1, spaceAfter=2,
            bulletFontName="CVSans", bulletFontSize=10.2,
        ),
        "links": ParagraphStyle("Links", parent=body, textColor=link, spaceAfter=3),
        "header_role": ParagraphStyle(
            "HeaderRole", parent=body, fontName="CVSansBold", textColor=DARK,
            fontSize=11.4, leading=15, spaceAfter=0,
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
        canvas.rect(0, -2, min(self.width, 51), 3, stroke=0, fill=1)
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
    caption = _SectionHeading(section["title"], styles["heading"])
    story = []
    for i, item in enumerate(section["items"]):
        blocks = _item_blocks(item, styles)
        if i == 0:
            # Put the heading *inside* the first entry's break group. For
            # long entries, its keepWithNext still links it to the title/body.
            blocks.insert(0, caption)
        if _stack_height(blocks, MAIN_WIDTH) < 198:
            story.append(KeepTogether(blocks))
        else:
            # Linking a long paragraph with keepWithNext would move the entire
            # entry to the next page even if its opening fits on this one.
            # Reserve room for headings and two body lines, then let subsequent
            # content use Platypus's natural paragraph/page breaks.
            opening_height = 0
            for block in blocks:
                height = block.wrap(MAIN_WIDTH, HEIGHT)[1]
                opening_height += block.getSpaceBefore() + block.getSpaceAfter()
                if block.style.name in {"Section", "Entry", "Meta"}:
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
            remaining.append(section)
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
    _register_fonts()
    output, root = Path(output), Path(root)
    profile = data["profile"]
    sections = [section for section in data.get("sections", ()) if section["items"]]
    styles, sidebar_styles = _typography(), _typography(dark=True)
    photo = _photo(root, profile["photo"]) if profile.get("photo") else None
    photo_size = 126 if photo else 0
    side_top = HEIGHT - (31 + photo_size + 11 if photo else 31)
    side, main, contact_story = _sidebar_content(
        profile, sections, side_top - BOTTOM, sidebar_styles,
    )

    name_lines = _hero_lines(profile["name"])
    width_at_one = max(pdfmetrics.stringWidth(line, "CVSansBold", 1) for line in name_lines)
    name_size = min(31, MAIN_WIDTH / max(1, width_at_one))
    role = _p(profile["title"], styles["header_role"]) if profile.get("title") else None
    role_height = role.wrap(MAIN_WIDTH, HEIGHT)[1] if role is not None else 0
    hero_height = 30 + len(name_lines) * (name_size + 4) + (role_height + 5 if role else 0)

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
            center_y = HEIGHT - 31 - photo_size / 2
            canvas.saveState()
            clip = canvas.beginPath()
            clip.circle(center_x, center_y, photo_size / 2)
            canvas.clipPath(clip, stroke=0, fill=0)
            canvas.drawImage(photo, center_x - photo_size / 2, center_y - photo_size / 2, photo_size, photo_size)
            canvas.restoreState()

        _draw_stack(canvas, side, SIDE_MARGIN, side_top, SIDE_WIDTH - 2 * SIDE_MARGIN)
        canvas.setFillColor(DARK)
        canvas.setFont("CVSansBold", name_size)
        baseline = HEIGHT - 15 - name_size
        for line in name_lines:
            canvas.drawString(MAIN_X, baseline, line)
            baseline -= name_size + 4
        if role is not None:
            role.drawOn(canvas, MAIN_X, HEIGHT - hero_height + 12)

    def paint_next(canvas, doc):
        # Continuation pages are not another résumé cover. Leave their full
        # width available for content, with only a small page number.
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, WIDTH, HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(MUTED)
        canvas.setFont("CVSans", 9)
        canvas.drawRightString(WIDTH - TOP, 23, str(doc.page))

    def frame(x, width, top):
        return Frame(
            x, BOTTOM, width, HEIGHT - top - BOTTOM,
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        )

    document = BaseDocTemplate(str(output), pagesize=A4, allowSplitting=1, invariant=1)
    document.addPageTemplates([
        PageTemplate(
            id="Inicio", frames=[frame(MAIN_X, MAIN_WIDTH, hero_height + 17)],
            onPage=paint_first, autoNextPageTemplate="Continuación",
        ),
        PageTemplate(
            id="Continuación", frames=[frame(TOP, WIDTH - 2 * TOP, TOP)],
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
