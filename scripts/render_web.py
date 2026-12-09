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
    group = " asset-group-single" if len(images) == 1 else ""
    thumbnails = []
    for image in images:
        src, alt = _text(image["src"]), _text(image["alt"])
        thumbnails.append(
            f'<a class="asset-link" href="{src}">'
            f'<img src="{src}" alt="{alt}" loading="lazy" decoding="async"></a>'
        )
    return f'<div class="asset-group{group}">{"".join(thumbnails)}</div>'


def _item(item):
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
    return "".join([
        '<article class="portfolio-card">',
        _images(item.get("images", [])),
        '<div class="card-content"><header class="card-header">',
        f'<h3>{_text(item["title"])}</h3>',
        f'<p class="item-subtitle">{_text(subtitle)}</p>' if subtitle else "",
        f'<p class="period">{_text(date)}</p>' if date else "",
        '</header>', body,
        f'<ul class="tech-tags" aria-label="Tecnologías">{technologies}</ul>' if technologies else "",
        f'<ul class="item-links">{links}</ul>' if links else "",
        '</div></article>',
    ])


def _section(section):
    key, label = _text(section["id"]), _text(section["title"])
    items = "".join(_item(item) for item in section["items"])
    aliases = {"formacion": ("estudios",), "cursos": ("movilidad", "movilidad-logros")}.get(key, ())
    legacy_anchor = "".join(f'<span id="{slug}" class="legacy-anchor" aria-hidden="true"></span>' for slug in aliases)
    return (
        f'<section class="section" id="{key}" aria-labelledby="titulo-{key}">'
        f'<div class="container">{legacy_anchor}'
        f'<header class="section-heading"><h2 id="titulo-{key}">{label}</h2></header>'
        f'<div class="cards">{items}</div></div></section>'
    )


def render_web(data, root: Path) -> str:
    """Return always-visible HTML, with no client-side content dependency."""
    profile = data["profile"]
    sections = [section for section in data["sections"] if section["items"]]
    nav = ['<a href="#sobre-mi">Sobre mí</a>']
    for section in sections:
        if section["id"] in {"experiencia", "formacion", "proyectos", "cursos", "habilidades"}:
            nav.append(f'<a href="#{_text(section["id"])}">{_text(section["title"])}</a>')
    links = "".join(f"<li>{_link(link)}</li>" for link in profile.get("links", []))
    location = profile.get("location")
    contact = ""
    if links or location:
        nav.append('<a class="nav-contact" href="#contacto">Contacto</a>')
        contact = (
            '<footer id="contacto" class="footer"><div class="container">'
            '<h2>Contacto</h2>'
            + (f'<p>{_text(location)}</p>' if location else "")
            + (f'<ul class="contact-list">{links}</ul>' if links else "")
            + '</div></footer>'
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
        sections="".join(_section(section) for section in sections),
        contact=contact,
    )
