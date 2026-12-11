"""Render the static portfolio from the same structured content as the PDF."""

from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit


def _text(value=""):
    return escape(value, quote=True)


def _paragraphs(value, css=""):
    class_attr = f' class="{css}"' if css else ""
    return "".join(
        f"<p{class_attr}>{_text(paragraph.strip())}</p>"
        for paragraph in value.split("\n\n")
        if paragraph.strip()
    )


def _link(link):
    url = link["url"]
    scheme = urlsplit(url).scheme.lower()
    if scheme not in {"", "http", "https", "mailto", "tel"} or not url:
        raise ValueError(f"Enlace no admitido: {url}")
    label = link["label"]
    value = link.get("value", "") or label
    accessible = (
        f' aria-label="{_text(label)}: {_text(value)}"' if label != value else ""
    )
    return f'<a href="{_text(url)}"{accessible}>{_text(value)}</a>'


def _images(images):
    if not images:
        return ""
    def image_link(image, feature=False):
        src, alt = _text(image["src"]), _text(image["alt"])
        style = " asset-main" if feature else " asset-thumb"
        return (
            f'<a class="asset-link{style}" href="{src}" aria-label="Ampliar: {alt}">'
            f'<img src="{src}" alt="{alt}" loading="lazy" decoding="async"></a>'
        )

    cover = image_link(images[0], feature=True)
    thumbs = ('<div class="asset-thumbs">'
              + "".join(image_link(image) for image in images[1:])
              + "</div>") if len(images) > 1 else ""
    return f'<div class="asset-group">{cover}{thumbs}</div>'


def _item(item, heading="h3", *, section_id=""):
    subtitle = item.get("subtitle")
    date = item.get("date")
    description = _paragraphs(item.get("description", ""))
    details = "".join(f"<li>{_text(detail)}</li>" for detail in item.get("details", []) if detail)
    technologies = "".join(
        f"<li>{_text(tech)}</li>" for tech in item.get("technologies", []) if tech
    )
    links = "".join(f"<li>{_link(link)}</li>" for link in item.get("links", []))
    body = (
        f'<div class="item-copy">{description}'
        + (f'<ul class="item-details">{details}</ul>' if details else "")
        + "</div>"
        if description or details else ""
    )
    date_class = "period" if section_id != "experiencia" else "period experience-date"
    extra = (
        body
        + (f'<ul class="tech-tags" aria-label="Tecnologías">{technologies}</ul>' if technologies else "")
        + (f'<ul class="item-links">{links}</ul>' if links else "")
    )
    if section_id == "experiencia" and extra:
        extra = f'<div class="experience-details">{extra}</div>'
    return "".join([
        '<article class="portfolio-card">',
        _images(item.get("images", [])),
        '<div class="card-content"><header class="card-header">',
        f'<{heading}>{_text(item["title"])}</{heading}>',
        f'<p class="item-subtitle">{_text(subtitle)}</p>' if subtitle else "",
        f'<p class="{date_class}">{_text(date)}</p>' if date else "",
        '</header>', extra,
        '</div></article>',
    ])


def _web_sections(sections):
    visible = []
    for section in sections:
        if section["id"] == "experiencia" and section.get("coaching_teams"):
            by_title = {item["title"]: item for item in section["items"]}
            teams, grouped = [], set()
            for team in section["coaching_teams"]:
                source = team.get("title")
                if source and source not in by_title:
                    continue
                entry = by_title.get(source, {})
                if source:
                    grouped.add(source)
                details = " · ".join(filter(None, (entry.get("date"), entry.get("description"))))
                teams.append(f'{team["label"]}: {details}' if details else team["label"])
            items = [item for item in section["items"] if item["title"] not in grouped]
            if teams:
                items.append({
                    "title": "Entrenador de baloncesto", "date": section.get("coaching_since"),
                    "description": "Equipos:", "details": teams, "coaching_period": section.get("coaching_period"),
                })
            visible.append({**section, "items": items})
        elif section["id"] == "cursos":
            certifications = [item for item in section["items"] if item.get("cv_certification")]
            courses = [item for item in section["items"] if not item.get("cv_certification")]
            if certifications:
                visible.append({**section, "id": "certificaciones", "title": "Certificaciones",
                                "items": certifications})
            if courses:
                visible.append({**section, "title": "Cursos", "items": courses})
        else:
            visible.append(section)
    return visible


def _experience_summary(items):
    def sector(label, detail, name, periods):
        if not periods:
            return ""
        ranges = " ".join(f'{r["start"]}:{r.get("end", "")}' for r in periods)
        return (
            f'<li class="experience-sector" data-sector="{name}" data-periods="{_text(ranges)}">'
            f'<p class="experience-sector-label" id="sector-{name}">{label}</p>'
            '<strong class="experience-total"></strong>'
            f'<meter min="0" max="60" value="0" aria-labelledby="sector-{name}"></meter>'
            f'<p class="experience-sector-detail">{detail}</p></li>'
        )

    rows = sector("Informática", "Empresas y prácticas", "informatica",
                  [it["work_period"] for it in items if it.get("work_period")])
    rows += sector("Baloncesto", "Trayectoria como entrenador", "baloncesto",
                   [it["coaching_period"] for it in items if it.get("coaching_period")])
    if not rows:
        return ""
    return (
        '<aside class="experience-summary" id="experiencia-acumulada" hidden aria-labelledby="experiencia-resumen">'
        '<h3 id="experiencia-resumen">Tiempo acumulado por sector</h3>'
        f'<ul>{rows}</ul>'
        '<p class="experience-note">Por meses, sin duplicar periodos solapados dentro de cada sector. '
        '<span class="experience-scale"></span></p></aside>'
    )


def _section(section, children=(), reserved=()):
    key, label = _text(section["id"]), _text(section["title"])
    nested = bool(section.get("parent"))
    heading, card_heading = ("h3", "h4") if nested else ("h2", "h3")
    if key == "formacion":
        studies = (
            [{"id": "estudios", "title": "Estudios", "parent": "formacion", "items": section["items"]}]
            if section["items"] else []
        )
        children = [*studies, *children]
    items = "" if key == "formacion" else "".join(_item(item, card_heading, section_id=key) for item in section["items"])
    aliases = {"certificaciones": ("movilidad", "movilidad-logros")}.get(key, ())
    legacy_anchor = "".join(
        f'<span id="{slug}" class="legacy-anchor" aria-hidden="true"></span>'
        for slug in aliases if slug not in reserved
    )
    carousel = {"proyectos": "Proyecto", "cursos": "Curso"}.get(key)
    if carousel and len(section["items"]) > 1:
        track_id = f"{key}-selector"
        items = (
            f'<div class="carousel-controls" hidden role="group" aria-label="Selector de {label.lower()}">'
            f'<button type="button" aria-controls="{track_id}" aria-label="{carousel} anterior" data-step="-1">←</button>'
            '<span class="carousel-count" role="status" aria-atomic="true"></span>'
            f'<button type="button" aria-controls="{track_id}" aria-label="{carousel} siguiente" data-step="1">→</button></div>'
            f'<div class="cards" id="{track_id}" data-carousel-track tabindex="0" role="region" '
            f'aria-label="{label}, usa las flechas izquierda y derecha">{items}</div>'
        )
    else:
        items = f'<div class="cards">{items}</div>' if items else ""
    header = f'<header class="section-heading"><{heading} id="titulo-{key}">{label}</{heading}></header>'
    summary = _experience_summary(section["items"]) if key == "experiencia" else ""
    content = legacy_anchor + header + summary + items
    if key == "formacion":
        # The award belongs to Formación on the website, but retains its own
        # ID and independent PDF rendering.
        academic = "".join(_section(child, reserved=reserved) for child in children
                           if child["id"] not in {"cursos", "reconocimientos"})
        courses = "".join(_section(child, reserved=reserved) for child in children
                          if child["id"] == "cursos")
        awards = "".join(_section(child, reserved=reserved) for child in children
                         if child["id"] == "reconocimientos")
        if academic and courses:
            content += f'<div class="education-layout"><div class="education-main">{academic}</div>{courses}</div>'
        else:
            content += academic + courses
        content += awards
    else:
        content += "".join(_section(child, reserved=reserved) for child in children)
    return (
        f'<section class="{"subsection" if nested else "section"}" id="{key}" aria-labelledby="titulo-{key}">'
        f'<div class="{"subsection-inner" if nested else "container"}">{content}</div></section>'
    )



def render_web(data, root: Path) -> str:
    """Return always-visible HTML, with no client-side content dependency."""
    profile = data["profile"]
    sections = _web_sections(data["sections"])
    top = [s for s in sections if not s.get("parent")]
    reserved = {s["id"] for s in sections}
    nav = ['<a href="#sobre-mi">Sobre mí</a>']
    for section in top:
        if section["id"] in {"experiencia", "formacion", "proyectos", "cursos", "habilidades"}:
            nav.append(f'<a href="#{_text(section["id"])}">{_text(section["title"])}</a>')
    contact_links = [link for link in profile.get("links", []) if link["label"] != "Portfolio online"]
    direct = [link for link in contact_links if urlsplit(link["url"]).scheme in {"mailto", "tel"}]
    profiles = [link for link in contact_links if link not in direct]
    location = profile.get("location")
    contact = ""
    if contact_links or location:
        nav.append('<a class="nav-contact" href="#contacto">Contacto</a>')
        methods = "".join(
            f'<li><a href="{_text(link["url"])}" class="contact-method">'
            f'<span class="contact-label">{_text(link["label"])}</span>'
            f'<strong>{_text(link.get("value") or link["label"])}</strong>'
            '<span class="contact-arrow" aria-hidden="true">→</span></a></li>'
            for link in direct
        )
        accounts = "".join(f"<li>{_link(link)}</li>" for link in profiles)
        contact = (
            '<footer id="contacto" class="footer"><div class="container">'
            '<div class="contact-panel"><div class="contact-intro">'
            '<h2>Contacto</h2>'
            + (f'<p class="contact-location">{_text(location)}</p>' if location else "")
            + '</div><div class="contact-options">'
            + (f'<ul class="contact-methods">{methods}</ul>' if methods else "")
            + (f'<ul class="contact-list" aria-label="Perfiles profesionales">{accounts}</ul>' if accounts else "")
            + '</div></div></div></footer>'
        )
    portrait = profile.get("photo")
    return Template((root / "templates/index.html").read_text(encoding="utf-8")).substitute(
        page_title=f'{_text(profile["name"])} | Portfolio',
        metadata=_text(f'{profile["name"]} · {profile["title"]}. {profile["summary"]}'),
        name=_text(profile["name"]),
        navigation="".join(nav),
        portrait=(
            f'<figure class="hero-image"><img src="{_text(portrait["src"])}" '
            f'alt="{_text(portrait["alt"])}" width="360" height="360" fetchpriority="high"></figure>'
            if portrait else ""
        ),
        location=f'<p class="kicker">{_text(location)}</p>' if location else "",
        professional_title=(
            f'<p class="professional-title">{_text(profile["title"])}</p>' if profile["title"] else ""
        ),
        summary=_paragraphs(profile["summary"], "intro"),
        project_link=(
            '<a href="#proyectos" class="btn">Ver proyectos</a>'
            if any(section["id"] == "proyectos" for section in sections) else ""
        ),
        sections="".join(
            _section(section, [s for s in sections if s.get("parent") == section["id"]], reserved)
            for section in top
        ),
        contact=contact,
    )
