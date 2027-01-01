"""The notice of a trial version (TRIAL_NOTICE): on every page for readers when it is on, on none when it is off."""
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from . import search_builder as make

BASE = Path(settings.BASE_DIR)
NOTICE = '<aside class="trial" aria-label="Trial version">'
SAYS = ("Trial version.", "not an official site of the Chamber", "read from the Chamber's documents by software and contain errors", "Check the official PDF before you quote.")
DEFAULT = settings.TRIAL_NOTICE  # as the test settings have it, read before any test overrides it


class EveryPageTests(SimpleTestCase):
    def test_every_page_template_extends_the_one_that_prints_the_notice(self):
        # A name with an underscore is a part of a page; feed_entry.html is the text of one entry of a feed.
        pages = [p for app in BASE.glob("*/templates") for p in app.rglob("*.html") if not p.name.startswith("_") and p.name not in ("base.html", "feed_entry.html")]
        self.assertGreaterEqual(len(pages), 30)
        for page in pages:
            with self.subTest(page=page.name):
                self.assertTrue(page.read_text(encoding="utf-8").startswith('{% extends "reader/base.html" %}'))
        self.assertEqual((BASE / "reader" / "templates" / "reader" / "base.html").read_text(encoding="utf-8").count(NOTICE), 1)


class NoticeTests(TestCase):
    PAGES = ("/", "/search/", "/topics/", "/members/", "/changes/", "/changes/latest/", "/downloads/", "/corrections/", "/report/", "/report/sent/", "/overview/56/",
             "/checks/56/", "/d/56K0007/", "/d/56K0007/timeline/", "/d/56K0007/compare/", "/d/56K0007/amendments/", "/d/56K0007/votes/", "/d/56K0007/doc/001/",
             "/d/56K0007/doc/001/cite/?block=p1-1")
    DATA = ("/healthz", "/api/v1/", "/api/v1/dossiers/56K0007/documents/", "/downloads/dossiers.csv")

    @classmethod
    def setUpTestData(cls):
        make.text(make.dossier(7, "Wetsvoorstel zeven"), "001", [("nl", "Een paragraaf.")])

    def body(self, path: str) -> str:
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, path)
        return (b"".join(response.streaming_content) if response.streaming else response.content).decode()

    def test_off_unless_the_environment_sets_it(self):
        self.assertIs(DEFAULT, False)

    @override_settings(TRIAL_NOTICE=False)
    def test_off_no_page_has_it(self):
        for path in self.PAGES:
            with self.subTest(path=path):
                self.assertNotIn("trial version", self.body(path).lower())

    @override_settings(TRIAL_NOTICE=True, SITE_CONTACT="")
    def test_on_every_page_has_it_once_above_its_content(self):
        for path in self.PAGES:
            with self.subTest(path=path):
                html = self.body(path)
                self.assertEqual(html.count(NOTICE), 1)
                self.assertLess(html.index(NOTICE), html.index('<main id="main">'))
                for words in SAYS:
                    self.assertIn(words, html)

    def test_an_unknown_address_gets_a_page_of_the_site(self):
        for on in (False, True):
            for path in ("/this-page-does-not-exist/", "/d/56K0999/"):
                with self.subTest(path=path, on=on), override_settings(TRIAL_NOTICE=on):
                    response = self.client.get(path)
                    self.assertContains(response, "<h1>Page not found</h1>", status_code=404)
                    self.assertEqual(response.content.decode().count(NOTICE), int(on))

    @override_settings(TRIAL_NOTICE=True)
    def test_answers_that_are_data_do_not_change(self):
        for path in self.DATA:
            with self.subTest(path=path):
                self.assertNotIn("trial version", self.body(path).lower())


class SettingTests(SimpleTestCase):
    def test_the_environment_switches_it_and_another_value_stops_the_start(self):
        for value, answer in (("1", "True"), ("0", "False"), (None, "False"), ("yes", "TRIAL_NOTICE must be 0 or 1")):
            with self.subTest(value=value):
                environ = {k: v for k, v in os.environ.items() if k != "TRIAL_NOTICE"} | {"DJANGO_SECRET_KEY": "test-only"} | ({"TRIAL_NOTICE": value} if value else {})
                done = subprocess.run([sys.executable, "-c", "from parliamentgit import settings; print(settings.TRIAL_NOTICE)"], cwd=BASE, env=environ,
                                      capture_output=True, text=True, timeout=60)
                self.assertIn(answer, done.stdout + done.stderr)
                self.assertEqual(done.returncode == 0, value != "yes")
