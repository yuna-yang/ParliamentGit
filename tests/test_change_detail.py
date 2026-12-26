from types import SimpleNamespace

from django.test import SimpleTestCase

from legislation.diffing import compare
from legislation.matching import find_matches, squeeze, trace
from sources.importer import import_case

from .test_compare import case
from .test_import_and_reader import ImportBase


def amendment(number, *texts, language="nl", role="proposed"):
    parts = [SimpleNamespace(role=role, language=language, text=t, anchor=f"p1-{i}") for i, t in enumerate(texts, 1)]
    return SimpleNamespace(number=number, document=SimpleNamespace(number="002"), parts=SimpleNamespace(all=lambda: parts))


LONG = "In afwijking van het eerste lid kan het directoraat-generaal een bijkomende termijn toestaan."


class GroupingTests(SimpleTestCase):
    def test_a_replacement_is_one_change(self):
        row = compare([("a", "De minister beslist binnen dertig dagen.")], [("b", "De bevoegde minister beslist binnen zestig dagen.")]).rows[0]
        changes = [p for p in row.parts if p["change"] is not None]
        self.assertEqual([(c["change"], c["removed"], c["added"]) for c in changes], [(0, "", "bevoegde"), (1, "dertig", "zestig")])
        self.assertEqual("".join(p["text"] for p in row.parts if p["change"] is None), "De minister beslist binnen  dagen.")
        self.assertEqual((row.left_text, row.right_text), ("De minister beslist binnen dertig dagen.", "De bevoegde minister beslist binnen zestig dagen."))
        self.assertIsNone(row.change(2))

    def test_whole_paragraph_rows(self):
        result = compare([("a", "Eerste lid."), ("b", "Tweede lid dat verdwijnt.")], [("c", "Eerste lid."), ("d", "Een geheel nieuw derde lid.")])
        kinds = {r.kind: r for r in result.rows}
        self.assertEqual(kinds["inserted"].change(0)["added"], "Een geheel nieuw derde lid.")
        self.assertEqual(kinds["deleted"].change(0)["removed"], "Tweede lid dat verdwijnt.")
        self.assertEqual([p["change"] for p in kinds["equal"].parts], [None])


class MatchingTests(SimpleTestCase):
    def test_added_words_found_inside_proposed_text(self):
        found = find_matches([amendment(1, "Artikel 5 wordt aangevuld als volgt: " + LONG), amendment(2, "Iets heel anders over de begroting van het jaar.")], "nl", LONG, LONG)
        self.assertEqual([(m.amendment.number, m.kind) for m in found], [(1, "contains")])

    def test_line_end_hyphens_quotes_and_spacing_do_not_hide_a_match(self):
        printed = "In afwijking van het eerste lid kan het directoraat- generaal een bij-komende  termijn toestaan."
        self.assertEqual([m.kind for m in find_matches([amendment(1, printed)], "nl", LONG, LONG)], ["contains"])

    def test_short_additions_never_match_by_containment(self):
        self.assertEqual(find_matches([amendment(1, "binnen zestig dagen na de aanvraag en niet later")], "nl", "zestig", "x"), [])

    def test_changed_paragraph_matches_a_nearly_equal_proposal(self):
        later = "De bevoegde minister beslist binnen zestig dagen na de ontvangst van de volledige aanvraag."
        found = find_matches([amendment(3, later.replace("zestig", "60"))], "nl", "zestig", later)
        self.assertEqual([(m.kind, m.similarity > 0.9) for m in found], [("paragraph", True)])

    def test_other_language_justification_and_unrelated_text_are_ignored(self):
        self.assertEqual(find_matches([amendment(1, LONG, language="fr"), amendment(2, LONG, role="justification")], "nl", LONG, LONG), [])

    def test_squeeze(self):
        self.assertEqual(squeeze("l’article  7-bis, « État »"), "larticle7bisétat")

    def test_trace_uses_the_comparison_for_its_two_versions(self):
        stage = lambda key: SimpleNamespace(key=key, languages=lambda: ["nl"], source=lambda: SimpleNamespace(document="doc-" + key))  # noqa: E731
        paragraphs = {"bill": [("b1", "De minister beslist binnen dertig dagen.")], "mid": [("m1", "De minister beslist binnen zestig dagen")],
                      "end": [("e1", "De minister beslist binnen zestig dagen.")], "far": [("f1", "Geheel andere bepaling over visserij.")]}
        out = trace([stage(k) for k in ("bill", "mid", "end", "far")], "nl", "De minister beslist binnen zestig dagen.",
                    lambda st, lang: paragraphs[st.key], known={"bill": ("", ""), "end": ("e1", "De minister beslist binnen zestig dagen.")})
        self.assertEqual([h["state"] for h in out], ["absent", "punctuation", "same", "absent"])
        out = trace([stage("bill"), stage("mid")], "nl", "De minister beslist binnen zestig dagen.", lambda st, lang: [("x", "De minister beslist binnen dertig dagen.")],
                    known={"bill": ("b1", "De minister beslist binnen dertig dagen.")})
        self.assertEqual([h["state"] for h in out], ["other-wording", "differs"])


class ChangePageTests(ImportBase):
    URL = "/d/55K9999/compare/change/?from=bill&to=committee&lang=nl"

    def setUp(self):
        super().setUp()
        import_case(case().manifest(), offline=True)

    def test_every_marked_change_links_to_its_detail(self):
        html = self.client.get("/d/55K9999/compare/?from=bill&to=committee&lang=nl").content.decode()
        self.assertEqual(html.count('class="chg"'), 2)
        self.assertIn('href="/d/55K9999/compare/change/?from=bill&amp;to=committee&amp;lang=nl&amp;row=0&amp;change=1"', html)
        self.assertIn('hx-target="#change-detail"', html)
        self.assertIn('<aside id="change-detail"', html)

    def test_detail_page_and_fragment(self):
        page = self.client.get(self.URL + "&row=0&change=1")
        html = page.content.decode()
        self.assertEqual(page.status_code, 200)
        for part in ("<del>dertig</del>", "<ins>zestig</ins>", "Back to the comparison", "/d/55K9999/doc/001/#p1-", "/d/55K9999/doc/002/#p1-",
                     "No amendment has been read for this dossier", "is kept as the printed sentence only and is joined to no amendment", "Bill as introduced", "</strong>:\n      different wording",
                     "by its document's own statement"):
            self.assertIn(part, html)
        fragment = self.client.get(self.URL + "&row=0&change=0", headers={"HX-Request": "true"}).content.decode()
        self.assertIn("<ins>bevoegde</ins>", fragment)
        self.assertIn("nothing at this place", fragment)
        self.assertNotIn("<html", fragment)

    def test_unknown_change_is_refused_with_an_explanation(self):
        for query in ("&row=99&change=0", "&row=0&change=7", "&row=x", "", "&row=1&change=0", "&row=-2&change=0", "&row=0&change=x"):
            with self.subTest(query=query):
                response = self.client.get(self.URL + query)
                self.assertEqual(response.status_code, 404)
                self.assertIn("not part of this comparison", response.content.decode())
        shown = self.client.get(self.URL + "&row=99", headers={"HX-Request": "true"})
        self.assertEqual(shown.status_code, 200)  # HTMX swaps only successful answers; the explanation must be seen
        self.assertEqual(self.client.get("/d/55K9999/compare/change/?from=nope&row=0&change=0").status_code, 404)
