"""The About page: the only place where the site says that it is a trial version."""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from . import search_builder as make

BASE = Path(settings.BASE_DIR)
NOTICE = ("<strong>Trial version.</strong> This is not an official site of the Chamber. It covers only the current term of the federal Chamber, since 2024. "
          "Texts and comparisons are read from the Chamber's documents by software and contain errors: columns can be joined, words cut or mixed up, "
          "footnotes mixed in. Check the official PDF before you quote.")
FOOTER = '<a href="/about/">About</a>'


class SourceTests(SimpleTestCase):
    def test_no_other_template_or_static_file_has_the_word(self):
        # feed_entry.html, the change page and the XML style sheet are among them, whatever data a test database holds.
        files = [p for app in BASE.glob("*/") if (app / "apps.py").is_file() or (app / "__init__.py").is_file()
                 for kind in ("templates", "static", "xslt") for p in (app / kind).rglob("*") if p.suffix in (".html", ".css", ".js", ".xsl", ".xslt", ".svg", ".txt", ".xml")]
        self.assertGreaterEqual(len(files), 35)
        self.assertIn("document.xsl", [p.name for p in files])
        having = [p.name for p in files if "trial" in p.read_text(encoding="utf-8").lower()]
        self.assertEqual(having, ["about.html"])


@override_settings(SITE_URL="https://wetten.example", DISCUSSION_SHOWN=True)
class AboutTests(TestCase):
    PAGES = ("/", "/search/", "/search/?q=paragraaf", "/topics/", "/members/", "/changes/", "/changes/latest/", "/downloads/", "/corrections/", "/report/",
             "/report/sent/", "/overview/56/", "/checks/56/", "/d/56K0007/", "/d/56K0007/timeline/", "/d/56K0007/compare/", "/d/56K0007/amendments/",
             "/d/56K0007/votes/", "/d/56K0007/discussion/", "/d/56K0007/doc/001/", "/d/56K0007/doc/001/cite/?block=p1-1")
    DATA = ("/healthz", "/api/v1/", "/api/v1/dossiers/56K0007/", "/api/v1/dossiers/56K0007/documents/", "/downloads/dossiers.csv", "/changes/feed/", "/d/56K0007/feed/")

    @classmethod
    def setUpTestData(cls):
        make.text(make.dossier(7, "Wetsvoorstel zeven"), "001", [("nl", "Een paragraaf.")])

    def body(self, path: str, status: int = 200) -> str:
        response = self.client.get(path)
        self.assertEqual(response.status_code, status, path)
        return (b"".join(response.streaming_content) if response.streaming else response.content).decode()

    def test_the_page_says_it_once_and_links_to_corrections_and_the_report(self):
        html = self.body("/about/")
        self.assertIn(NOTICE, html)
        self.assertEqual(html.lower().count("trial"), 1)
        main = html[html.index("<main"):html.index("</main>")]
        for link in ('href="/corrections/"', 'href="/report/"', 'href="/downloads/"'):
            self.assertIn(link, main)

    def test_the_site_is_called_by_its_name_and_never_by_the_old_one(self):
        for path, status in [(p, 200) for p in self.PAGES + ("/about/",) + self.DATA] + [("/this-page-does-not-exist/", 404)]:
            with self.subTest(path=path):
                html = self.body(path, status)
                self.assertNotIn("parliament git", html.lower())
                if path not in self.DATA:
                    self.assertIn('<header class="site"><div class="in"><a href="/">Belgian Law Diff</a>', html)
                    self.assertRegex(html, r"<title>[^<]*Belgian Law Diff</title>")

    def test_the_contact_is_the_one_of_the_settings_or_none(self):
        with override_settings(SITE_CONTACT=""):
            html = self.body("/about/")
            self.assertNotIn("Responsible", html)
            self.assertIn('<a href="/report/">Reporting an error</a> through this site is not open yet.', html)
        with override_settings(SITE_CONTACT="Jan <jan@wetten.example>"):
            html = self.body("/about/")
            self.assertIn("Responsible for this site: Jan &lt;jan@wetten.example&gt;.", html)
            self.assertIn('<a href="/report/">report the error</a>', html)

    def test_every_page_links_to_it_and_no_other_says_it(self):
        for path, status in [(p, 200) for p in self.PAGES] + [("/this-page-does-not-exist/", 404), ("/d/56K0999/", 404)]:
            with self.subTest(path=path):
                html = self.body(path, status)
                self.assertEqual(html.count(FOOTER), 1)
                self.assertNotIn("trial", html.lower())

    def test_no_file_feed_or_data_answer_says_it(self):
        for path in self.DATA:
            with self.subTest(path=path):
                self.assertNotIn("trial", self.body(path).lower())

    def test_an_unknown_address_gets_a_page_of_the_site(self):
        for path in ("/this-page-does-not-exist/", "/d/56K0999/"):
            html = self.body(path, 404)
            self.assertIn("<h1>Page not found</h1>", html)
            self.assertIn('<a href="/search/">Search</a>', html)
