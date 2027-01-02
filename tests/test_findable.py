"""What search engines are told: the one setting, robots.txt, the sitemap, the address and the title of each page."""
import re
from xml.etree import ElementTree

from django.test import SimpleTestCase, TestCase, override_settings

from reader.templatetags.titles import MAX, short_title

from . import search_builder as make

SITE = "https://wetten.example"
HEADER = "X-Robots-Tag"
PAGES = ("/", "/about/", "/topics/", "/members/", "/changes/", "/downloads/", "/corrections/", "/overview/56/", "/d/56K7/", "/d/56K7/timeline/",
         "/d/56K7/compare/", "/d/56K7/amendments/", "/d/56K7/votes/", "/d/56K7/doc/001/")
LONG = ("Wetsvoorstel tot wijziging van de wet van 29 februari 2024 tot invoering van boek II van het Strafwetboek, teneinde een algemeen "
        "omgangsverbod in te voeren met minderjarigen voor daders met een verhoogd recidiverisico.")


class WithDossier(TestCase):
    @classmethod
    def setUpTestData(cls):
        make.text(make.dossier(7, LONG), "001", [("nl", "Een paragraaf.")])

    def address(self, path: str) -> str | None:
        html = self.client.get(path).content.decode()
        found = re.findall(r'<link rel="canonical" href="([^"]+)">', html)
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None


@override_settings(SITE_URL=SITE, SEARCH_ENGINES=False)
class KeptOutTests(WithDossier):
    def test_every_answer_says_so(self):
        for path in (*PAGES, "/search/", "/report/", "/robots.txt", "/healthz", "/api/v1/", "/downloads/dossiers.csv", "/changes/feed/",
                     "/review/login/", "/no-such-page/", "/d/56K999/", "/d/56K7"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).headers.get(HEADER), "noindex")

    def test_nothing_is_blocked_or_the_header_would_not_be_read(self):
        text = self.client.get("/robots.txt").content.decode()
        self.assertEqual([line for line in text.splitlines() if line.startswith("Disallow")], ["Disallow:"])
        self.assertNotIn("Sitemap", text)
        self.assertNotIn("trial", text.lower())
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 404)


@override_settings(SITE_URL=SITE, SEARCH_ENGINES=True)
class LetInTests(WithDossier):
    def test_pages_may_be_listed_and_a_few_never(self):
        for path in (*PAGES, "/?page=1"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(HEADER, response.headers)
        for path in ("/search/", "/search/?q=wet", "/report/", "/report/?page=/d/56K7/", "/?q=wet", "/?compared=1", "/d/56K7/doc/001/cite/?block=p1-1"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).headers.get(HEADER), "noindex")
                self.assertIsNone(self.address(path))

    def test_robots_blocks_the_pages_of_one_change_and_names_the_sitemap(self):
        lines = self.client.get("/robots.txt").content.decode().splitlines()
        self.assertEqual(lines, ["User-agent: *", "Disallow: /d/*/compare/change/", "Disallow: /r/*/d/*/compare/change/", "", f"Sitemap: {SITE}/sitemap.xml"])

    def test_the_sitemap_has_the_main_page_of_every_dossier_and_each_address_is_the_one_the_page_names(self):
        make.dossier(12, "Wetsvoorstel twaalf")
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.headers["Content-Type"], "application/xml; charset=utf-8")
        found = [e.text for e in ElementTree.fromstring(response.content).iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(found, [SITE + path for path in ("/", "/about/", "/d/56K7/", "/d/56K12/")])
        for address in found:
            self.assertEqual(self.address(address.removeprefix(SITE)), address)

    def test_a_page_has_one_address(self):
        for path, main in (("/?page=1", "/"), ("/?page=999", "/"), ("/d/56K0007/", "/d/56K7/"), ("/d/56K0007/votes/", "/d/56K7/votes/"),
                           ("/d/56K7/compare/?lang=nl", "/d/56K7/compare/"), ("/overview/56/?sort=changed", "/overview/56/")):
            with self.subTest(path=path):
                self.assertEqual(self.address(path), SITE + main)
        for path in ("/no-such-page/", "/d/56K999/"):
            self.assertIsNone(self.address(path))

    def test_a_later_page_of_the_list_is_a_page_of_its_own_and_one_past_the_end_is_the_last(self):
        for number in range(100, 152):
            make.dossier(number, f"Wetsvoorstel {number}")
        self.assertEqual(self.address("/?page=2"), f"{SITE}/?page=2")
        # The mark a sharing site adds makes it no other page; a later page of a list with other options is not the first.
        shared = self.client.get("/?utm_source=x")
        self.assertNotIn("X-Robots-Tag", shared.headers)
        self.assertEqual(self.address("/?utm_source=x"), f"{SITE}/")
        self.assertIsNone(self.address("/overview/56/?sort=changed&page=2"))
        self.assertEqual(self.address("/?page=99"), f"{SITE}/?page=2")
        self.assertIn("<title>Dossiers of the Belgian Chamber, page 2 · Belgian Law Diff</title>", self.client.get("/?page=2").content.decode())

    def test_without_an_address_of_its_own_the_site_names_none(self):
        with override_settings(SITE_URL="", DEBUG=False):
            self.assertIsNone(self.address("/d/56K7/"))
            self.assertEqual(self.client.get("/sitemap.xml").status_code, 404)
            self.assertNotIn("Sitemap", self.client.get("/robots.txt").content.decode())

    def test_titles_say_what_the_bill_is_about(self):
        short = "Wetsvoorstel … teneinde een algemeen omgangsverbod in te voeren…"
        for path, rest in (("", "56K7"), ("timeline/", "Timeline · 56K7"), ("votes/", "Votes · 56K7"), ("amendments/", "Amendments · 56K7"),
                           ("compare/", "Compare versions · 56K7"), ("doc/001/", "56K0007001")):
            with self.subTest(path=path):
                self.assertIn(f"<title>{short} · {rest} · Belgian Law Diff</title>", self.client.get(f"/d/56K7/{path}").content.decode())


@override_settings(SITE_URL=SITE, SEARCH_ENGINES=True)
class ReleaseTests(TestCase):
    def test_a_release_names_the_page_of_its_dossier(self):
        from django.test import RequestFactory
        from django.urls import resolve

        from reader.findable import main_address

        for path, main in (("/r/3/d/56K7/", "/d/56K7/"), ("/r/3/d/56K7/compare/", "/d/56K7/compare/"), ("/r/3/d/56K7/compare/change/", "")):
            request = RequestFactory().get(path)
            request.resolver_match = resolve(path)
            self.assertEqual(main_address(request)["main_address"], SITE + main if main else "")


class ShortTitleTests(SimpleTestCase):
    def test_short_titles(self):
        for title, short in (
            ("Wetsvoorstel betreffende de contractuele arbeid in het spoorwezen.", "Wetsvoorstel betreffende de contractuele arbeid in het spoorwezen"),
            (LONG, "Wetsvoorstel … teneinde een algemeen omgangsverbod in te voeren…"),
            ("Voorstel tot oprichting van een parlementaire onderzoekscommissie naar de werking van de spoorwegen", "Voorstel tot oprichting van een parlementaire onderzoekscommissie…"),
            ("x" * 200, None), ("", ""),
        ):
            with self.subTest(title=title[:40]):
                out = short_title(title)
                self.assertLessEqual(len(out), MAX + 1)
                if short is not None:
                    self.assertEqual(out, short)
