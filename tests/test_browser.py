import functools
import os
import threading
import unittest
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, message, *args):
        pass


class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = Path(__file__).resolve().parents[1] / "build"
        if not (build / "portfolio/index.html").is_file():
            raise RuntimeError("Genera la vista real: python scripts/build.py")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=build))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/portfolio/"
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.close_server)
        launch = {}
        if browser := os.environ.get("PORTFOLIO_CHROMIUM"):
            launch["executable_path"] = browser
        cls.browser = cls.pw.chromium.launch(**launch)
        cls.addClassCleanup(cls.browser.close)

    @classmethod
    def close_server(cls):
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def page(self, width, height, **options):
        ctx = self.browser.new_context(viewport={"width": width, "height": height}, **options)
        self.addCleanup(ctx.close)
        page = ctx.new_page()
        page.goto(self.base, wait_until="networkidle")
        return page

    def assert_cards_and_assets(self, page):
        projects = page.locator("#proyectos article")
        self.assertEqual(projects.locator("h3").all_text_contents()[:5],
                         ["GestionaTeam", "BasketStats", "Tapicerías Deluxe", "TermaEbro", "Baloncesto Dominicos"])
        self.assertTrue(all(card.is_visible() for card in projects.all()))
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), page.viewport_size["width"] + 1)
        for image in projects.locator("img").all():
            image.scroll_into_view_if_needed()
            image.evaluate("el => el.decode()")
            self.assertTrue(image.get_attribute("alt").strip())
        for rel in ("icon", "apple-touch-icon"):
            icon = page.locator(f'link[rel="{rel}"]').get_attribute("href")
            self.assertEqual(icon, "img/Perfil.png")
            self.assertTrue(page.request.get(self.base + icon).ok)

    def test_phone_navigation_keyboard_images_and_cv_download(self):
        page = self.page(375, 780, is_mobile=True, has_touch=True, accept_downloads=True)
        menu = page.get_by_role("button", name="Menú", exact=True)
        menu.focus()
        self.assertEqual(menu.get_attribute("aria-expanded"), "false")
        self.assertEqual(menu.get_attribute("aria-controls"), "navegacion-principal")
        menu.press("Enter")
        self.assertEqual(menu.get_attribute("aria-expanded"), "true")
        page.keyboard.press("Escape")
        self.assertEqual(menu.get_attribute("aria-expanded"), "false")
        self.assertTrue(menu.evaluate("(el) => document.activeElement === el"))
        menu.press("Space")
        page.locator("#navegacion-principal").get_by_role("link", name="Proyectos").press("Enter")
        self.assertTrue(page.url.endswith("#proyectos"))
        self.assertEqual(menu.get_attribute("aria-expanded"), "false")
        self.assert_cards_and_assets(page)
        with page.expect_download() as download:
            page.get_by_role("link", name="Descargar CV").click()
        self.assertEqual(download.value.suggested_filename, "CV_Ruben_Palacio.pdf")
        self.assertTrue(Path(download.value.path()).read_bytes().startswith(b"%PDF-"))
        response = page.request.get(self.base + "CV_Ruben_Palacio.pdf")
        self.assertTrue(response.ok)
        self.assertIn("application/pdf", response.headers["content-type"])

    def test_projects_selector_and_dominicos_portada(self):
        for width in (360, 1320):
            page = self.page(width, 900, reduced_motion="reduce")
            track = page.locator("#proyectos-selector")
            previous = page.get_by_role("button", name="Proyecto anterior")
            next_project = page.get_by_role("button", name="Proyecto siguiente")
            counter = page.locator("#proyectos .carousel-count")
            counter.wait_for(state="visible")
            self.assertEqual(counter.inner_text(), "1 / 5")
            self.assertEqual(previous.get_attribute("aria-disabled"), "true")
            next_project.click()
            page.wait_for_function("document.querySelector('#proyectos .carousel-count').textContent === '2 / 5'")
            previous.click()
            expect(counter).to_have_text("1 / 5")
            track.press("End")
            page.wait_for_function("document.querySelector('#proyectos .carousel-count').textContent === '5 / 5'")
            self.assertEqual(next_project.get_attribute("aria-disabled"), "true")
            photo = page.get_by_role("link", name="Ampliar: Portada de Baloncesto Dominicos Zaragoza, con el nombre del club en blanco y rojo")
            photo.locator("img").evaluate("el => el.decode()")
            self.assertIn("dominicos-portada.jpg", photo.get_attribute("href"))
            photo.press("Enter")
            self.assertTrue(page.get_by_role("dialog").is_visible())
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog")).to_be_hidden()
            expect(photo).to_be_focused()
            track.press("ArrowLeft")
            page.wait_for_function("document.querySelector('#proyectos .carousel-count').textContent === '4 / 5'")
            self.assertTrue(page.locator("#formacion #cursos").count() == 1)

    def test_course_selector_is_independent_and_reaches_every_course(self):
        for width in (360, 1320):
            with self.subTest(width=width):
                page = self.page(width, 900, reduced_motion="reduce", has_touch=width == 360)
                courses = page.locator("#cursos")
                track = courses.locator("#cursos-selector")
                counter = courses.locator(".carousel-count")
                previous = courses.get_by_role("button", name="Curso anterior")
                following = courses.get_by_role("button", name="Curso siguiente")
                self.assertEqual(following.get_attribute("aria-controls"), "cursos-selector")
                expect(previous).to_have_attribute("aria-disabled", "true")
                rows, columns = (2, 2) if width >= 1024 else (1, 1)
                last = 18 // rows - columns

                def position(index):
                    first = index * rows + 1
                    return f"{first}–{first + 3} / 18" if rows == 2 else f"{first} / 18"

                expect(counter).to_have_text(position(0))
                for index in range(1, last + 1):
                    following.click()
                    expect(counter).to_have_text(position(index))
                    card = track.locator("article").nth(index * rows)
                    self.assertTrue(card.evaluate(
                        """el => Math.abs(el.getBoundingClientRect().left -
                        el.parentElement.getBoundingClientRect().left) < 3"""
                    ))
                expect(following).to_have_attribute("aria-disabled", "true")
                previous.press("Enter")
                expect(counter).to_have_text(position(last - 1))
                track.press("Home")
                expect(counter).to_have_text(position(0))
                track.press("ArrowRight")
                expect(counter).to_have_text(position(1))
                track.press("End")
                expect(counter).to_have_text(position(last))
                expect(page.locator("#proyectos .carousel-count")).to_have_text("1 / 5")
                expect(page.locator("#certificaciones .carousel-controls")).to_have_count(0)
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width + 1)

    def test_desktop_education_grid_and_mobile_stack(self):
        for width in (1024, 1440, 390):
            with self.subTest(width=width):
                page = self.page(width, 900, reduced_motion="reduce")
                def box(selector):
                    return page.locator(selector).bounding_box()

                formation = page.locator("#formacion")
                expect(formation.get_by_role("heading", name="Formación", level=2)).to_have_count(1)
                self.assertEqual(formation.get_by_role("heading", level=3).all_text_contents(),
                                 ["Estudios", "Certificaciones", "Cursos", "Reconocimientos"])
                self.assertEqual(page.locator("#estudios").count(), 1)
                expect(page.locator("#estudios").get_by_role("heading", level=4)).to_have_count(2)
                self.assertLess(box("#titulo-formacion")["y"], box("#titulo-estudios")["y"])
                self.assertLess(box("#titulo-formacion")["y"], box("#titulo-cursos")["y"])

                main = box(".education-main")
                courses = box("#cursos")
                track = box("#cursos-selector")
                award = box("#reconocimientos")
                academic = box("#certificaciones")
                self.assertGreaterEqual(award["y"], max(academic["y"] + academic["height"],
                                                         courses["y"] + courses["height"]))
                self.assertAlmostEqual(award["x"], main["x"], delta=1)
                self.assertAlmostEqual(award["width"], box("#formacion > .container")["width"], delta=1)
                expect(page.locator("#reconocimientos")).to_contain_text("Bronce en AragónSkills 2025")
                course_one = box("#cursos-selector article:nth-child(1)")
                course_two = box("#cursos-selector article:nth-child(2)")
                if width >= 1024:
                    self.assertAlmostEqual(main["width"], 2 * courses["width"], delta=1)
                    self.assertLessEqual(main["x"] + main["width"], courses["x"])
                    self.assertAlmostEqual(main["y"], courses["y"], delta=1)
                    for selector in ("#estudios .cards", "#certificaciones .cards"):
                        first, second = box(f"{selector} article:nth-child(1)"), box(f"{selector} article:nth-child(2)")
                        self.assertAlmostEqual(first["y"], second["y"], delta=1)
                        self.assertAlmostEqual(first["width"], second["width"], delta=1)
                        self.assertLess(first["x"], second["x"])
                    course_three = box("#cursos-selector article:nth-child(3)")
                    course_four = box("#cursos-selector article:nth-child(4)")
                    course_five = box("#cursos-selector article:nth-child(5)")
                    self.assertAlmostEqual(course_one["x"], course_two["x"], delta=1)
                    self.assertLess(course_one["y"], course_two["y"])
                    self.assertLess(course_one["height"], 163)
                    self.assertLess(course_two["height"], 163)
                    self.assertAlmostEqual(course_one["height"], course_two["height"], delta=2)
                    self.assertAlmostEqual(course_one["y"], box("#estudios .cards article:first-child")["y"], delta=3)
                    self.assertAlmostEqual(track["y"] + track["height"], academic["y"] + academic["height"], delta=3)
                    self.assertAlmostEqual(course_three["x"], course_four["x"], delta=1)
                    self.assertAlmostEqual(course_one["y"], course_three["y"], delta=1)
                    self.assertAlmostEqual(course_two["y"], course_four["y"], delta=1)
                    self.assertAlmostEqual(course_one["width"], course_three["width"], delta=1)
                    self.assertLessEqual(course_four["x"] + course_four["width"], track["x"] + track["width"] + 1)
                    self.assertGreaterEqual(course_five["x"], track["x"] + track["width"] - 1)
                else:
                    self.assertAlmostEqual(main["width"], courses["width"], delta=1)
                    self.assertLessEqual(main["y"] + main["height"], courses["y"])
                    self.assertGreaterEqual(course_two["x"], track["x"] + track["width"] - 1)
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width + 1)

    def test_web_certifications_and_coaching(self):
        for width in (360, 1320):
            page = self.page(width, 900, java_script_enabled=False)
            coach = page.locator("#experiencia article").filter(has_text="Old School Basket")
            expect(coach.get_by_role("heading", name="Entrenador de baloncesto")).to_be_visible()
            expect(coach).to_contain_text("Desde septiembre de 2022")
            self.assertEqual(coach.locator(".item-details li").all_text_contents(),
                             ["Old School Basket", "Baloncesto Dominicos", "Casademont Zaragoza Cantera"])
            expect(coach.locator(".item-details + .item-closing")).to_have_text(
                "Organización, gestión y dirección de equipos de baloncesto; liderazgo, comunicación y resolución de problemas."
            )
            self.assertEqual(
                page.locator("#certificaciones article h4").all_text_contents(),
                ["Permiso de conducir B y vehículo propio", "Curso de Entrenador Nivel 1"],
            )
            expect(page.locator("#cursos article")).to_have_count(18)
            expect(page.locator("#cursos .carousel-controls")).to_be_hidden()
            expect(page.locator("#cursos-selector")).not_to_have_class("carousel-track")
            expect(page.locator("#cursos").get_by_role("link", name="Ver certificado de Excel")).to_be_visible()
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width + 1)

    def test_experience_totals_advance_without_a_rebuild_and_do_not_double_count(self):
        for width in (360, 1320):
            with self.subTest(width=width):
                page = self.page(width, 900)
                # The actual data has four IT entries (two are placements),
                # an ongoing role and a single coaching trajectory.
                page.clock.install(time=datetime(2025, 12, 11, 9, tzinfo=timezone.utc))  # 11 Dec 2025, Madrid morning.
                page.reload(wait_until="networkidle")
                it = page.locator('[data-sector="informatica"]')
                coach = page.locator('[data-sector="baloncesto"]')
                summary = page.locator("#experiencia-acumulada")
                last_job = page.locator("#experiencia article").last
                expect(summary).to_be_visible()
                self.assertGreater(summary.bounding_box()["y"],
                                   last_job.bounding_box()["y"] + last_job.bounding_box()["height"])
                expect(summary).not_to_contain_text("Por meses")
                expect(summary).not_to_contain_text("Escala común")
                expect(it.locator(".experience-total")).to_have_text("10 meses")
                expect(coach.locator(".experience-total")).to_have_text("3 años y 3 meses")
                it.evaluate("el => el.dataset.periods += ' 2025-04:2025-06'")  # Overlap, not extra tenure.
                page.evaluate("window.dispatchEvent(new Event('pageshow'))")
                expect(it.locator(".experience-total")).to_have_text("10 meses")
                page.clock.set_system_time(datetime(2026, 12, 11, 9, tzinfo=timezone.utc))  # 11 Dec 2026.
                page.evaluate("window.dispatchEvent(new Event('pageshow'))")
                expect(it.locator(".experience-total")).to_have_text("1 año y 6 meses")
                expect(coach.locator(".experience-total")).to_have_text("4 años y 3 meses")
                expect(it.locator("meter")).to_have_attribute("value", "18")
                expect(coach.locator("meter")).to_have_attribute("value", "51")

    def test_experience_skills_contact_and_removed_text(self):
        for width, theme in ((360, "light"), (1292, "dark")):
            with self.subTest(width=width, theme=theme):
                page = self.page(width, 900, color_scheme=theme)
                expect(page.locator("#experiencia article")).to_have_count(5)
                expect(page.locator("#experiencia .experience-date").first).to_have_text("Junio 2026 – Actualidad")
                expect(page.locator("#experiencia")).to_contain_text("Oficina Técnica de Gobierno del Dato")
                expect(page.locator("#habilidades .tech-tags li").filter(has_text="Flutter")).to_be_visible()
                expect(page.locator("#habilidades")).to_contain_text("Comunicación efectiva")
                expect(page.locator("#sobre-mi")).not_to_contain_text("Zaragoza, España")
                footer = page.locator("#contacto")
                expect(footer).to_contain_text("Zaragoza, España")
                expect(footer.locator('a[href^="mailto:"]')).to_have_count(1)
                expect(footer.locator('a[href^="tel:"]')).to_have_count(1)
                expect(footer.get_by_role("link", name="LinkedIn")).to_be_visible()
                expect(footer.get_by_role("link", name="GitHub")).to_be_visible()
                expect(footer.get_by_role("link", name="Portfolio online")).to_have_count(0)
                expect(page.locator("#formacion")).not_to_contain_text("Flexibilidad para desplazamientos")
                expect(page.locator("#formacion")).not_to_contain_text("Prevención de Riesgos Laborales")
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width + 1)

    def test_desktop_and_without_javascript(self):
        page = self.page(1440, 900, java_script_enabled=False)
        self.assertTrue(page.locator("#navegacion-principal").get_by_role("link", name="Proyectos").is_visible())
        self.assertFalse(page.get_by_role("button", name="Menú", exact=True).is_visible())
        self.assert_cards_and_assets(page)
        self.assertEqual(page.get_by_role("link", name="Descargar CV").get_attribute("href"), "CV_Ruben_Palacio.pdf")
