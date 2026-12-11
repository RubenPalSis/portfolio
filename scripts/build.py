"""Generate the portfolio and its CV from one validated content snapshot."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from pypdf import PdfReader

from render_cv import build_pdf
from render_web import render_web

ROOT = Path(__file__).resolve().parents[1]
CV_NAME = "CV_Ruben_Palacio.pdf"
LEGACY_REDIRECT = """<!doctype html>
<html lang="es"><meta charset="utf-8"><title>Portfolio de Rubén Palacio</title>
<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=../">
<p>El portfolio se ha movido. <a href="../">Ir al portfolio</a>.</p></html>
"""


def object_fields(value, optional, required):
    if not isinstance(value, dict) or set(value) - (optional | required):
        raise ValueError(f"Campos inesperados; se admiten {sorted(optional | required)}")
    if not required <= value.keys():
        raise ValueError(f"Faltan campos: {sorted(required - value.keys())}")


def string(value, label, *, optional=False):
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ValueError(f"{label}: se esperaba texto no vacío")
    return value.strip()


def array(value, label):
    if not isinstance(value, list):
        raise ValueError(f"{label}: se esperaba una lista en orden de presentación")
    return value


def local_asset(path, root):
    decoded = unquote(path)
    if not decoded.startswith("img/") or any(p in {"", ".", ".."} for p in decoded.split("/")) or "\\" in decoded:
        raise ValueError(f"Ruta de recurso no válida: {path}")
    p = (root / decoded).resolve()
    if not p.is_relative_to(root / "img") or not p.is_file():
        raise ValueError(f"No existe el recurso: {path}")
    return decoded


def url(value, assets, root, *, local=False):
    value = string(value, "url")
    parsed = urlsplit(value)
    if not parsed.scheme and not parsed.netloc:
        if local and (parsed.query or parsed.fragment):
            raise ValueError(f"Ruta de imagen no válida: {value}")
        assets.add(local_asset(parsed.path, root))
    elif not local and parsed.scheme == "https" and parsed.hostname and not parsed.username:
        pass
    elif not local and parsed.scheme in {"mailto", "tel"} and parsed.path and not parsed.netloc:
        pass
    else:
        raise ValueError(f"Enlace no admitido: {value}")
    return value


MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio",
          "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def work_period(value):
    object_fields(value, {"end"}, {"start"})
    clean = {key: string(month, key) for key, month in value.items()}
    for key, month in clean.items():
        if not re.fullmatch(r"[1-9][0-9]{3}-(?:0[1-9]|1[0-2])", month):
            raise ValueError(f"{key}: se esperaba una fecha AAAA-MM")
    if "end" in clean and clean["end"] < clean["start"]:
        raise ValueError("El fin de la experiencia es anterior al inicio")
    return clean


def period_label(period, *, coaching=False):
    def month(value, separator=" "):
        year, month_number = value.split("-")
        return MONTHS[int(month_number) - 1] + separator + year

    start, end = period["start"], period.get("end")
    if coaching and not end:
        return "Desde " + month(start, " de ")
    return month(start).capitalize() + " – " + (month(end).capitalize() if end else "Actualidad")


def load_content(path, root=ROOT):
    data = json.loads(path.read_text(encoding="utf-8"))
    object_fields(data, set(), {"profile", "sections"})
    assets = {"img/Perfil.png"}

    def links(entries):
        result = []
        for ent in array(entries, "links"):
            object_fields(ent, {"value"}, {"label", "url"})
            link = {"label": string(ent["label"], "label"), "url": url(ent["url"], assets, root)}
            if ent.get("value"):
                link["value"] = string(ent["value"], "value")
            result.append(link)
        return result

    def picture(value):
        object_fields(value, set(), {"src", "alt"})
        return {
            "src": url(value["src"], assets, root, local=True),
            "alt": string(value["alt"], "alt"),
        }

    profile = data["profile"]
    object_fields(profile, {"location", "photo", "links"}, {"name", "title", "summary"})
    for key in ("name", "title", "summary", "location"):
        if key in profile:
            profile[key] = string(profile[key], key, optional=key == "location")
    if "photo" in profile:
        profile["photo"] = picture(profile["photo"])
    profile["links"] = links(profile.get("links", []))

    ids = set()
    sections = []
    for section in array(data["sections"], "sections"):
        object_fields(section, {"parent", "coaching_teams", "coaching_since", "coaching_period", "coaching_summary"}, {"id", "title", "items"})
        section_id = string(section["id"], "id")
        if not re.fullmatch(r"[a-z][a-z0-9-]*", section_id) or section_id in ids or section_id in {"inicio", "contacto", "sobre-mi", "certificaciones"}:
            raise ValueError(f"ID de sección inválido, reservado o duplicado: {section_id}")
        ids.add(section_id)
        title = string(section["title"], "title")
        items = []
        for item in array(section["items"], "items"):
            object_fields(item, {"subtitle", "date", "description", "cv_summary", "cv_certification", "cv_featured", "project_type", "work_period", "details", "technologies", "links", "images"}, {"title"})
            clean = {"title": string(item["title"], "title")}
            for key in ("subtitle", "date", "description", "cv_summary"):
                if key in item:
                    value = string(item[key], key, optional=True)
                    if value:
                        clean[key] = value
            if "work_period" in item:
                if section_id != "experiencia" or "date" in item:
                    raise ValueError("work_period solo se admite en Experiencia y reemplaza date")
                clean["work_period"] = work_period(item["work_period"])
                clean["date"] = period_label(clean["work_period"])
            for flag in ("cv_certification", "cv_featured"):
                if flag in item:
                    if section_id != "cursos" or not isinstance(item[flag], bool):
                        raise ValueError(f"{flag} debe ser booleano y solo se admite en Cursos")
                    clean[flag] = item[flag]
            if "project_type" in item:
                kind = string(item["project_type"], "project_type")
                if section_id != "proyectos" or kind not in {"Web", "App", "PWA"}:
                    raise ValueError("project_type se admite en Proyectos: Web, App o PWA")
                clean["project_type"] = kind
            for key in ("details", "technologies"):
                clean[key] = [s for t in array(item.get(key, []), key) if (s := string(t, key, optional=True))]
            clean["links"] = links(item.get("links", []))
            clean["images"] = [picture(v) for v in array(item.get("images", []), "images")]
            items.append(clean)
        normalized = {"id": section_id, "title": title, "items": items}
        if "parent" in section:
            normalized["parent"] = string(section["parent"], "parent")
        if "coaching_since" in section:
            if "coaching_teams" not in section:
                raise ValueError("coaching_since requiere coaching_teams")
            normalized["coaching_since"] = string(section["coaching_since"], "coaching_since")
        if "coaching_summary" in section:
            if "coaching_teams" not in section:
                raise ValueError("coaching_summary requiere coaching_teams")
            normalized["coaching_summary"] = string(section["coaching_summary"], "coaching_summary")
        if "coaching_period" in section:
            if "coaching_teams" not in section or "coaching_since" in section:
                raise ValueError("coaching_period requiere coaching_teams y reemplaza coaching_since")
            normalized["coaching_period"] = work_period(section["coaching_period"])
            normalized["coaching_since"] = period_label(normalized["coaching_period"], coaching=True)
        if "coaching_teams" in section:
            if section_id != "experiencia":
                raise ValueError("coaching_teams solo se admite en Experiencia")
            teams = []
            for team in array(section["coaching_teams"], "coaching_teams"):
                object_fields(team, {"title"}, {"label"})
                teams.append({key: string(value, key) for key, value in team.items()})
            normalized["coaching_teams"] = teams
        sections.append(normalized)

    parents = {s["id"] for s in sections if "parent" not in s}
    for section in sections:
        if "parent" in section and section["parent"] not in parents:
            raise ValueError(f"{section['id']}: la sección padre debe existir y no estar anidada")
    grouped = []
    for section in sections:
        if "parent" in section:
            continue
        children = [s for s in sections if s.get("parent") == section["id"] and s["items"]]
        if section["items"] or children:
            grouped.extend([section, *children])
    return {"profile": profile, "sections": grouped}, assets


def validate_pdf(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("No se generó el PDF")
    reader = PdfReader(path, strict=True)
    if not reader.pages:
        raise ValueError("El PDF no contiene páginas")
    for page in reader.pages:
        if abs(float(page.mediabox.width) - 595.28) > 1 or abs(float(page.mediabox.height) - 841.89) > 1:
            raise ValueError("El CV debe tener tamaño A4")
        if not page.extract_text().strip():
            raise ValueError("El CV contiene una página sin texto seleccionable")


def build_site(data_path, output, root=ROOT):
    data, assets = load_content(data_path, root)
    output = output.resolve()
    # Protect existing directories not produced by this builder.
    if output.exists() and not (output / ".nojekyll").is_file():
        raise ValueError("La carpeta de salida ya existe y no es una salida de este generador")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".portfolio-", dir=output.parent) as tmp:
        temp = Path(tmp) / "site"
        temp.mkdir()
        (temp / "index.html").write_text(render_web(data, root), encoding="utf-8")
        build_pdf(data, temp / CV_NAME, root)
        validate_pdf(temp / CV_NAME)
        for rel in {"styles.css", "script.js", *assets}:
            destination = temp / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, destination)
        for verification in root.glob("google*.html"):
            shutil.copyfile(verification, temp / verification.name)
        (temp / "123456").mkdir()
        (temp / "123456/index.html").write_text(LEGACY_REDIRECT, encoding="utf-8")
        (temp / ".nojekyll").touch()
        # A failed render/validation above leaves the previous local site intact.
        if output.exists():
            previous = Path(tmp) / "previous"
            output.rename(previous)
            try:
                temp.rename(output)
            except OSError:
                previous.rename(output)
                raise
        else:
            temp.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/portfolio.json")
    parser.add_argument("--output", type=Path, default=ROOT / "build/portfolio")
    args = parser.parse_args()
    output = build_site(args.data, args.output)
    print(f"Web y CV listos en {output}")


if __name__ == "__main__":
    main()
