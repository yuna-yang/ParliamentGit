"""The order of a comparison and of the start page, and the heading of every view of a dossier."""
import re
from unittest import mock

from sources.importer import import_case

from .test_change_overview import Base
from .test_compare import case
from .test_import_and_reader import ImportBase


class ComparisonOrderTests(Base):
    def setUp(self):
        super().setUp()
        self.load()
        self.build()

    def page(self, cross=None) -> str:
        with mock.patch("reader.checks.bounds_line", return_value=cross):
            return self.client.get("/d/56K7/compare/").content.decode()

    def in_order(self, page: str, *parts: str) -> None:
        places = []
        for part in parts:
            self.assertEqual(page.count(part), 1, part)
            places.append(page.index(part))
        self.assertEqual(places, sorted(places))

    def test_title_choice_warning_text_explanations(self):
        self.in_order(self.page(), '<h1 lang="nl">', '<form class="inline"', "No editor has checked them.</summary>", '<div id="compare-tools">', 'class="diff">',
                      'id="change-detail"', '<h2 id="about-comparison-h">', 'id="text-changed"', "<summary>How to read the counts</summary>",
                      "<summary>How the comparison is made</summary>")

    def test_the_line_on_the_methods_stands_above_the_text_unless_all_agree(self):
        for disagree, agreed in ((True, False), (False, False), (False, True)):
            with self.subTest(disagree=disagree, agreed=agreed):
                page = self.page({"disagree": disagree, "agreed": agreed, "rows": [{"number": "001", "text": "said"}], "href": "/checks/56/"})
                self.in_order(page, *(('id="cross-check"', 'class="diff">') if not agreed else ('class="diff">', 'id="cross-check"')))
                before = page[:page.index('id="cross-check"')]
                self.assertEqual(before.count("<details"), before.count("</details>"))  # not folded

    def test_the_folded_warning_says_that_recognised_footnotes_are_left_out(self):
        """Footnotes the software recognised are no paragraphs of a version (fix item CNT-4)."""
        page = self.page()
        self.in_order(page, "No editor has checked them.</summary>",
                      "a note at the foot of a page that the software did not recognise is compared along with the text", 'class="diff">')
        self.assertNotIn("footnotes printed at the foot of a page are compared", page)

    def test_unread_text_is_said_above_the_text(self):
        with mock.patch("reader.views.unread_passages", return_value=[{"stage": {"label": "X"}, "document": {"code_raw": "D", "number": "001"}, "pages": [(1, "p1-1")]}]):
            page = self.page()
        self.in_order(page, "Not all of these versions could be read", 'class="diff">')

    def test_a_refused_address_does_not_fold_the_warning_with_the_counts(self):
        response = self.client.get("/d/56K7/compare/?foo=1")
        self.assertEqual(response.status_code, 400)
        page = response.content.decode()
        self.assertIn("These versions were found by software and not checked by an editor", page)
        self.assertNotIn("<summary>How to read the counts</summary>", page)

    def test_the_discussion_is_headed_by_the_title(self):
        with self.settings(DISCUSSION_SHOWN=True):
            page = self.client.get("/d/56K7/discussion/").content.decode()
        self.assertRegex(page, r'<h1 lang="nl">[^<]+</h1>')
        self.assertIn('<h2 class="view">Discussion of the articles</h2>', page)

    def test_the_dossier_page_keeps_its_counts_open(self):
        page = self.client.get("/d/56K7/").content.decode()
        self.assertIn('<h2 id="text-changed-h">', page)
        self.assertNotIn("<summary>How to read the counts</summary>", page)


class HeadingTests(ImportBase):
    def test_the_title_heads_every_view(self):
        import_case(case().manifest(), offline=True)
        title = re.search(r'<h1 lang="nl">(.*?)</h1>', self.client.get("/d/55K9999/").content.decode())[1]
        self.assertTrue(title)
        for path, view in (("timeline/", "Timeline"), ("amendments/", "Amendments"), ("votes/", "Decisions in plenary"), ("compare/", None),
                           ("compare/change/?from=bill&to=committee&lang=nl&row=0&change=1", "One change in the text")):
            with self.subTest(path=path):
                page = self.client.get("/d/55K9999/" + path).content.decode()
                self.assertEqual(re.findall(r"<h1.*?</h1>", page), [f'<h1 lang="nl">{title}</h1>'])
                if view:
                    self.assertIn(f'<h2 class="view">{view}</h2>', page)

    def test_start_page_tells_search_and_filter_apart(self):
        import_case(case().manifest(), offline=True)
        page = self.client.get("/").content.decode()
        places = [page.index(part) for part in ('<h2 id="search">', 'aria-label="Search titles and texts"', '<h2 id="dossiers">', 'aria-label="Filter the list of dossiers"', '<ul class="plain dossiers">')]
        self.assertEqual(places, sorted(places))
        filtered = self.client.get("/", {"q": "zzz"}).content.decode()
        self.assertEqual(filtered.count('aria-label="Search titles and texts"'), 1)
        self.assertLess(filtered.index('<ul class="plain dossiers">'), filtered.index('<h2 id="search">'))
