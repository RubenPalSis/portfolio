import copy
import json
import re
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import CV_NAME, build_site

SOURCE = ROOT / "data/portfolio.json"


def text(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value)).split())


def pdf_text(reader):
    return [" ".join((p.extract_text() or "").split()) for p in reader.pages]


class BuildTest(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.temp = Path(cache.name)
        self.output = self.temp / "portfolio"
        self.data_path = self.temp / "test.json"
        self.data = json.loads(SOURCE.read_text(encoding="utf-8"))

    def regenerate(self):
        self.data_path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        build_site(self.data_path, self.output)
        return (
            text((self.output / "index.html").read_text(encoding="utf-8")),
            PdfReader(self.output / CV_NAME, strict=True),
        )

    def assertBoth(self, website, reader, *values):
        pdf = " ".join(pdf_text(reader))
        for value in values:
            self.assertIn(value, website)
            self.assertIn(value, pdf)

    def test_edit_move_delete_and_empty_section(self):
        projects = next(s["items"] for s in self.data["sections"] if s["id"] == "proyectos")
        temp_project = {
            "title": "ZPProyecto Temporal 910",
            "project_type": "App",
            "description": "Descripcion de prueba original ZX910",
            "technologies": ["TecnologiaZX910"],
        }
        projects.insert(0, temp_project)
        self.data["sections"].append({"id": "test-empty", "title": "Seccion sin fichas 910", "items": []})
        site, pdf = self.regenerate()
        self.assertBoth(site, pdf, temp_project["title"])
        self.assertIn("ZPProyecto Temporal 910 - App", pdf_text(pdf)[0])
        self.assertIn(temp_project["description"], site)
        self.assertIn("TecnologiaZX910", site)
        self.assertNotIn("TecnologiaZX910", " ".join(pdf_text(pdf)))
        self.assertNotIn("Seccion sin fichas 910", site + " ".join(pdf_text(pdf)))
        for output in (site, " ".join(pdf_text(pdf))):
            self.assertLess(output.index(temp_project["title"]), output.index("GestionaTeam"))

        temp_project.update(title="Proyecto Renombrado ZX910", description="Nueva descripcion ZX910", project_type="PWA")
        projects.append(projects.pop(0))
        site, pdf = self.regenerate()
        self.assertBoth(site, pdf, temp_project["title"])
        self.assertIn("Proyecto Renombrado ZX910 - PWA", pdf_text(pdf)[0])
        self.assertIn(temp_project["description"], site)
        self.assertNotIn(temp_project["description"], " ".join(pdf_text(pdf)))
        for output in (site, " ".join(pdf_text(pdf))):
            self.assertNotIn("ZPProyecto Temporal 910", output)
            self.assertNotIn("Descripcion de prueba original ZX910", output)
            self.assertGreater(output.index(temp_project["title"]), output.index("Baloncesto Dominicos"))

        projects.pop()
        site, pdf = self.regenerate()
        for key, value in temp_project.items():
            if key != "project_type" and isinstance(value, str):
                self.assertNotIn(value, site + " ".join(pdf_text(pdf)))
        self.assertNotIn("TecnologiaZX910", site + " ".join(pdf_text(pdf)))

    def test_experience_education_projects_and_mobility(self):
        site, pdf = self.regenerate()
        for output in (site, " ".join(pdf_text(pdf))):
            self.assertLess(output.index("ZierzoWare"), output.index("Grado Superior en Desarrollo"))
        self.assertLess(site.index("Grado Superior en Desarrollo"), site.index("Ciberseguridad y Hacking Ético"))
        self.assertLess(site.index("Permiso de conducir B y vehículo propio"), site.index("GestionaTeam"))
        self.assertEqual(site.count("Permiso de conducir B y vehículo propio"), 1)
        self.assertEqual(" ".join(pdf_text(pdf)).count("Permiso de conducir B y vehículo propio"), 1)
        html = (self.output / "index.html").read_text(encoding="utf-8")
        training = html.split('<section class="section" id="formacion"', 1)[1].split('<section class="section" id="proyectos"', 1)[0]
        self.assertIn('id="cursos"', training)
        self.assertIn("Permiso de conducir B y vehículo propio", training)
        certifications, web_courses = training.split('<section class="subsection" id="cursos"', 1)
        self.assertIn('id="certificaciones"', certifications)
        self.assertIn('id="movilidad"', certifications)
        self.assertLess(certifications.index("Permiso de conducir B y vehículo propio"),
                        certifications.index("Curso de Entrenador Nivel 1"))
        self.assertNotIn("Curso de Entrenador Nivel 1", web_courses)
        self.assertIn("AI Fluency for Educators", web_courses)
        self.assertIn("https://baloncestodominicos.com/", html)
        self.assertTrue((self.output / "img/dominicos-portada.jpg").is_file())
        self.assertIn("https://baloncestodominicos.com/", [
            obj.get_object().get("/A", {}).get("/URI")
            for page in pdf.pages
            for obj in page.get("/Annots", [])
        ])

    def test_experience_periods_share_dates_and_validate_ranges(self):
        site, pdf = self.regenerate()
        self.assertBoth(site, pdf, "Junio 2026 – Actualidad", "Desde septiembre de 2022")
        html = (self.output / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-periods="2026-06: 2025-10:2026-01 2025-03:2025-06 2023-03:2023-06"', html)
        self.assertIn('data-periods="2022-09:"', html)
        self.assertNotIn("Tiempo acumulado por sector", " ".join(pdf_text(pdf)))
        first = self.data["sections"][0]["items"][0]
        for invalid in ({"start": "2026-13"}, {"start": "2026-06", "end": "2026-05"}):
            first["work_period"] = invalid
            with self.assertRaises(ValueError):
                self.regenerate()

    def test_pdf_sidebar_uses_compact_projects_and_omits_award_links_and_skills(self):
        sections = {section["id"]: section for section in self.data["sections"]}
        site, pdf = self.regenerate()
        first, *rest = pdf_text(pdf)
        printed = " ".join([first, *rest])
        html = (self.output / "index.html").read_text(encoding="utf-8")
        uris = {
            obj.get_object().get("/A", {}).get("/URI")
            for page in pdf.pages
            for obj in page.get("/Annots", [])
        }
        for item in sections["reconocimientos"]["items"]:
            self.assertBoth(site, pdf, item["title"])
            self.assertIn(item["description"], site)
            self.assertNotIn(item["description"], printed)
            for link in item["links"]:
                self.assertIn(link["label"], site)
                self.assertIn(link["url"], html)
                self.assertNotIn(link["label"], printed)
                self.assertNotIn(link["url"], uris)
        for item in sections["habilidades"]["items"]:
            self.assertIn(item["title"], site)
            self.assertNotIn(item["title"], printed)
        self.assertNotIn("HABILIDADES", printed)
        self.assertIn("PROYECTOS", first)
        self.assertNotIn("PROYECTOS", " ".join(rest))
        for item in sections["proyectos"]["items"]:
            self.assertIn(f'{item["title"]} - {item["project_type"]}', first)
            self.assertIn(item["description"], site)
            self.assertNotIn(item["description"], printed)
            self.assertEqual(first.count(f'{item["title"]} - {item["project_type"]}'), 1)

    def test_compact_cv_coaching_jobs_and_courses(self):
        sections = {section["id"]: section for section in self.data["sections"]}
        site, pdf = self.regenerate()
        self.assertEqual(len(pdf.pages), 1)
        printed, = pdf_text(pdf)
        self.assertLess(printed.index("PROYECTOS"), printed.index("CERTIFICACIONES"))
        self.assertIn("Ciberseguridad y Hacking Ético - BIG school - 2026", printed)
        self.assertNotIn("CURSOS Y CERTIFICACIONES", printed)
        self.assertNotIn("MOVILIDAD", printed)
        sidebar = printed.split("CERTIFICACIONES", 1)[1].split("SOBRE MÍ", 1)[0]
        self.assertIn("Permiso de conducir B y vehículo propio", sidebar)
        self.assertIn("Curso de Entrenador Nivel 1 - Federación Aragonesa de Baloncesto - 2023", sidebar)
        self.assertLess(sidebar.index("Permiso de conducir B"), sidebar.index("Curso de Entrenador Nivel 1"))
        self.assertNotIn("Ciberseguridad", sidebar)
        education = printed.split("FORMACIÓN", 1)[1]
        self.assertNotIn("CURSOS", printed)
        self.assertNotIn("Curso de Entrenador Nivel 1", education)
        self.assertIn("Excel Avanzado - Fundación Piquer - 2025", education)
        courses = sections["cursos"]["items"]
        for item in courses:
            self.assertIn(item["title"], site)
            if item.get("cv_featured"):
                self.assertIn(item["title"], education)
            elif not item.get("cv_certification"):
                self.assertNotIn(item["title"] + " - ", printed)
        anthropic = [item["title"] for item in courses if item.get("subtitle") == "Anthropic"]
        self.assertEqual(len(anthropic), 13)
        self.assertEqual(len(set(anthropic)), len(anthropic))
        self.assertIn("Building with the Claude API - Anthropic - 2026", education)
        self.assertNotIn("AI Fluency for Educators", education)
        self.assertEqual(printed.count("Permiso de conducir B y vehículo propio"), 1)
        self.assertIn("Certificaciones", site)
        self.assertIn("Entrenador de baloncesto · Desde septiembre de 2022 Equipos:", printed)
        self.assertEqual(printed.count("Entrenador de baloncesto"), 1)
        teams = ["Old School Basket", "Baloncesto Dominicos", "Casademont Zaragoza Cantera"]
        coach_block = printed.split("Entrenador de baloncesto · Desde septiembre de 2022 Equipos:", 1)[1]
        self.assertEqual([coach_block.index(t) for t in teams], sorted(coach_block.index(t) for t in teams))
        self.assertIn("Old School Basket", site)
        self.assertIn("Desde septiembre de 2022", site)
        self.assertNotIn("Agosto 2025 – Actualidad", site)
        for job in sections["experiencia"]["items"]:
            if summary := job.get("cv_summary"):
                self.assertIn(summary, printed)
                self.assertNotIn(summary, site)
                for detail in job["details"]:
                    self.assertIn(detail, site)
                    self.assertNotIn(detail, printed)
        self.assertIn("Carta de recomendación del Ayuntamiento de Zaragoza", printed)

        # Removing a club's shared entry also removes its CV listing.
        sections["experiencia"]["items"] = [
            job for job in sections["experiencia"]["items"] if job["title"] != "Dominicos"
        ]
        _, pdf = self.regenerate()
        self.assertEqual(" ".join(pdf_text(pdf)).count("Baloncesto Dominicos"), 1)

    def test_training_links_remain_on_the_website_only(self):
        sections = {section["id"]: section for section in self.data["sections"]}
        sections["formacion"]["items"][0]["links"] = [
            {"label": "Enlace de formación de prueba", "url": "https://example.org/formacion"}
        ]
        site, pdf = self.regenerate()
        html = (self.output / "index.html").read_text(encoding="utf-8")
        uris = {
            obj.get_object().get("/A", {}).get("/URI")
            for page in pdf.pages
            for obj in page.get("/Annots", [])
        }
        self.assertIn("https://baloncestodominicos.com/", uris)
        for section_id in ("cursos", "formacion"):
            for item in sections[section_id]["items"]:
                for link in item.get("links", []):
                    self.assertIn(link["url"], html)
                    self.assertIn(link["label"], site)
                    self.assertNotIn(link["label"], " ".join(pdf_text(pdf)))
                    self.assertFalse(any(uri and uri.endswith(link["url"]) for uri in uris))

    def test_recommendation_is_only_in_recognitions_on_the_web(self):
        _, pdf = self.regenerate()
        html = (self.output / "index.html").read_text(encoding="utf-8")
        experience, rest = html.split('<section class="section" id="formacion"', 1)
        award = rest.split('id="reconocimientos"', 1)[1].split('id="proyectos"', 1)[0]
        self.assertNotIn("CartaRecomendacion_redacted.pdf", experience)
        self.assertIn('href="img/CartaRecomendacion_redacted.pdf"', award)
        self.assertEqual(html.count('href="img/CartaRecomendacion_redacted.pdf"'), 1)
        self.assertIn("Carta de recomendación del Ayuntamiento de Zaragoza", " ".join(pdf_text(pdf)))
        self.assertTrue((self.output / "img/CartaRecomendacion_redacted.pdf").is_file())

    def test_build_keeps_previous_outputs_if_pdf_fails(self):
        self.regenerate()
        before = {name: (self.output / name).read_bytes() for name in ("index.html", CV_NAME)}
        self.data["profile"]["summary"] = "Esto no debe alcanzar la salida si falla la compilación."
        for error in (RuntimeError("PDF fallido"), None):
            with patch("build.build_pdf", side_effect=error):
                with self.assertRaises((RuntimeError, ValueError)):
                    self.regenerate()
            for name, contents in before.items():
                self.assertEqual(contents, (self.output / name).read_bytes())

    def test_three_pages_heading_links_type_and_first_page_only(self):
        profile = self.data["profile"]
        projects = next(s["items"] for s in self.data["sections"] if s["id"] == "experiencia")
        for n in range(20):
            projects.append({
                "title": f"Proyecto prueba bloque {n:02}",
                "subtitle": "Subtitulo para paginacion",
                "description": ("Contenido ficticio para una ficha breve y legible. " * 3).strip(),
                "technologies": ["TecnologiaXYZ", "FrameworkXYZ"],
                "links": [{"label": f"Recurso ficticio {n:02}", "url": "https://example.org/cv"}],
            })
        site, pdf = self.regenerate()
        pages = pdf_text(pdf)
        self.assertGreaterEqual(len(pages), 3)
        self.assertBoth(site, pdf, "Proyecto prueba bloque 00", "Proyecto prueba bloque 19")
        self.assertIn(profile["name"].casefold(), pages[0].casefold())
        self.assertTrue(len(pdf.pages[0].images) >= 1)
        for page, page_text in zip(pdf.pages[1:], pages[1:]):
            self.assertNotIn(profile["name"].casefold(), page_text.casefold())
            self.assertNotIn("contacto", page_text.casefold())
            self.assertEqual(len(page.images), 0)
        annotations = [
            obj.get_object().get("/A", {})
            for p in pdf.pages
            for obj in p.get("/Annots", [])
        ]
        self.assertIn("https://example.org/cv", [a.get("/URI") for a in annotations])
        for n in range(20):
            page = next(p for p in pages if f"Proyecto prueba bloque {n:02}" in p)
            self.assertIn(f"Recurso ficticio {n:02}", page)
        body_sizes = set()
        for page in pdf.pages:
            def visit(fragment, cm, tm, font, size):
                if "Contenido ficticio para una ficha" in fragment:
                    body_sizes.add(round(size, 1))
            page.extract_text(visitor_text=visit)
        self.assertEqual(len(body_sizes), 1)
        for section in self.data["sections"]:
            if section["id"] in {"habilidades", "cursos"}:
                continue
            # An overview section that is in the sidebar may be uppercase.
            title = section["title"].casefold()
            first = section["items"][0]["title"].casefold()
            self.assertTrue(any(title in p.casefold() and first in p.casefold() for p in pages), title)

    def test_safe_paths_and_public_files(self):
        self.regenerate()
        assets = [p.relative_to(self.output).as_posix() for p in self.output.rglob("*") if p.is_file()]
        self.assertNotIn("data/portfolio.json", assets)
        self.assertNotIn("img/Excel_Piquer.pdf", assets)
        self.assertIn("123456/index.html", assets)
        invalid = copy.deepcopy(self.data)
        invalid["profile"]["links"].append({"label": "mal", "url": "javascript:alert(1)"})
        self.data = invalid
        with self.assertRaises(ValueError):
            self.regenerate()
