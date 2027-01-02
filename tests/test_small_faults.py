"""Faults found in the interface review of 2 January 2027: the way back from a change, what is announced, the hint, the skip links."""
import re

from legislation.models import TextStage
from sources.importer import import_case

from .test_compare import case
from .test_import_and_reader import ImportBase

Q = "?from=bill&to=committee&lang=nl"
HX = {"HX-Request": "true"}
HINT = "Select any marked word"


class ComparisonTests(ImportBase):
    def setUp(self):
        super().setUp()
        import_case(case().manifest(), offline=True)

    def html(self, address: str, **headers) -> str:
        return self.client.get(address, headers=headers).content.decode()

    def test_the_detail_links_to_its_change_in_the_text(self):
        page = self.html(f"/d/55K9999/compare/{Q}&row=0&change=1")
        self.assertEqual(page.count('<a class="back" href="#c0-1">'), 2)  # at the start and the end of the detail
        self.assertEqual(page.count('id="c0-1"'), 1)
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_page_of_one_change_links_to_it_in_the_comparison(self):
        page = self.html(f"/d/55K9999/compare/change/{Q}&row=0&change=1")
        self.assertIn('&amp;lang=nl#c0-1">Back to the comparison</a>', page)
        self.assertNotIn('class="back"', page)  # the text is not on this page

    def test_only_the_line_of_the_counts_is_announced(self):
        page = self.html(f"/d/55K9999/compare/{Q}")
        self.assertNotIn("aria-live", page)
        self.assertEqual(page.count('<p class="vh" id="compare-status" role="status"></p>'), 1)
        fragment = self.html(f"/d/55K9999/compare/{Q}", **HX)
        status = re.search(r'<p id="compare-status" hx-swap-oob="innerHTML">(.*?)</p>', fragment, re.S)[1]
        self.assertIn("Dutch: 1 paragraph changed, 0 moved, 0 added, 0 removed, 1 unchanged.", status)
        self.assertNotIn("<", status)

    def test_an_error_is_announced(self):
        fragment = self.html("/d/55K9999/compare/?from=nothing", **HX)
        self.assertIn('<p id="compare-status" hx-swap-oob="innerHTML">That version is not known for this dossier.</p>', fragment)

    def test_choosing_other_versions_clears_the_detail(self):
        fragment = self.html(f"/d/55K9999/compare/{Q}", **HX)
        self.assertRegex(fragment, r'<div id="change-detail" hx-swap-oob="innerHTML"><p class="small hint">No change selected\. Choose a marked word')
        self.assertNotIn('hx-swap-oob="innerHTML"', self.html(f"/d/55K9999/compare/{Q}"))

    def test_the_hint_stands_only_where_words_are_marked(self):
        self.assertEqual(self.html(f"/d/55K9999/compare/{Q}").count(HINT), 1)
        same = self.html("/d/55K9999/compare/?from=bill&to=bill&lang=nl")
        self.assertIn("No difference found", same)
        self.assertNotIn(HINT, same)
        self.assertNotIn(HINT, self.html("/d/55K9999/compare/?from=nothing"))

    def test_same_text_by_statement_has_no_hint(self):
        bill, later = TextStage.objects.get(key="bill"), TextStage.objects.get(key="committee")
        later.same_as = bill
        later.save()
        page = self.html(f"/d/55K9999/compare/{Q}")
        self.assertIn("These two versions are the same text by", page)
        self.assertNotIn(HINT, page)

    def test_skip_links(self):
        home, compare = self.html("/"), self.html(f"/d/55K9999/compare/{Q}")
        for page in (home, compare):
            self.assertRegex(page, r'<body>\s*<a class="skip" href="#main">')
            self.assertIn('<main id="main" tabindex="-1">', page)
        self.assertIn('<a class="skip" href="#compare-result">', compare)
        self.assertNotIn("#compare-result", home)

    def test_a_paragraph_moved_without_another_word_has_no_hint(self):
        from types import SimpleNamespace

        from django.template.loader import render_to_string

        from legislation.diffing import compare

        result = compare([("a", "Artikel een over de eerste zaak."), ("b", "Artikel twee over iets anders."), ("c", "Artikel drie over het einde.")],
                         [("b", "Artikel twee over iets anders."), ("c", "Artikel drie over het einde."), ("a", "Artikel een over de eerste zaak.")])
        self.assertEqual((result.identical, result.counts["moved"]), (False, 1))
        self.assertFalse(any(part["change"] is not None for row in result.rows for part in row.parts))
        html = render_to_string("reader/_compare_result.html", {"result": result, "marked": False, "left": SimpleNamespace(label="a"), "right": SimpleNamespace(label="b"),
                                                                "dossier": SimpleNamespace(code="55K9999"), "frozen": True, "left_doc": SimpleNamespace(number="001"),
                                                                "right_doc": SimpleNamespace(number="002"), "urls": {}})
        self.assertNotIn(HINT, html)

    def test_style_keeps_the_gap_and_the_size_of_the_boxes(self):
        from pathlib import Path

        from django.conf import settings

        css = (Path(settings.BASE_DIR) / "reader/static/reader/site.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"del \+ ins, ins \+ del \{ margin-left: \.25em; \}")
        self.assertRegex(css, r"input\[type=checkbox\], input\[type=radio\] \{ width: 1\.5rem; height: 1\.5rem;")
