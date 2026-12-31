"""The second search behind the check of the signatories: the sheet's stored blocks and the stored dossier page, each
name looked for without the amendment reader and without the parser of the page (signatories-0.2, plan item SIG-1)."""
from datetime import date
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from crosscheck.models import AGREE, CONFLICT, DISAGREE, UNANSWERED
from crosscheck.rules import signatories as rules
from crosscheck.signatories import author_lines, broken_bracket, nearest, on_page, places

WORDS = {"1": "Bea Sample", "2": "Cor D'Example", "3": "Dan Mocker", "4": "Eva Mocker Longname"}
REGISTER = {key: [name] for key, name in WORDS.items()}


def page(*authors, code="56K0007002"):
    rows = "".join(f'<tr>\n<td>\n</td>\n<td class="x">\n\n<img alt="lid"> <a href="showpage.cfm?key=1">{name}</a> Groep A <small><i>(AUTEUR)</i></small>\n\n</td>\n</tr>\n' for name in authors)
    return f'<tr><td><a href="/56K0007001.pdf">001</a></td></tr><td>Zed, Before (AUTEUR)</td><tr><td><a href="/{code}.pdf">002</a></td></tr>\n{rows}<a href="/56K0007003.pdf">003</a><td>Zed, After (AUTEUR)</td>'


class SearchTests(SimpleTestCase):
    def test_a_name_on_its_own_line_is_told_from_a_name_in_a_sentence(self):
        blocks = [("p1-1", "Omdat het zo is.\nBEA SAMPLE (Groep A)"), ("p1-2", "volgens Bea Sample (Groep A) is dit"), ("p1-3", "Bea Sam-\nple"), ("p1-4", "Béa\nSample (Groep"), ("p1-5", "Bea Samples")]
        self.assertEqual(places(blocks, ["Bea Sample"]), (["p1-1", "p1-3", "p1-4"], ["p1-2"]))
        self.assertEqual(places([("p1-1", "Cor D’Example (B)")], ["Cor D'Example"]), (["p1-1"], []))
        self.assertEqual(places(blocks, [""]), ([], []))

    def test_the_author_lines_of_one_document(self):
        lines = author_lines(page("Bea, Sample", "Cor, D&#39;Example"), "56K0007002")
        self.assertEqual(lines, ["Bea, Sample Groep A (AUTEUR)", "Cor, D'Example Groep A (AUTEUR)"])
        self.assertEqual((on_page(lines, "Cor, D'Example"), on_page(lines, "Dan Mocker")), ([lines[1]], []))
        self.assertIsNone(author_lines(page("Bea, Sample"), "56K0009002"))

    def test_the_nearest_name_of_the_register(self):
        for printed, key in {"Bea Sampel (Groep A)": "1", "Béa Sample": "1", "Cor D’Exampel (B)": "2", "Eva Mocker (B)": "4", "Dan Mokker": "3",
                             "Alfred Sample": "", "Sample": "", "Somebody Else": "", "Dan": "", "Dan Mocker PS": "3"}.items():
            with self.subTest(printed):
                self.assertEqual(nearest(printed, REGISTER), key)
        self.assertEqual(nearest("Ann Test", {"1": ["Ana Test"], "2": ["Anna Test"]}), "")  # two come equally near
        self.assertEqual(nearest("Ann Tester", {"1": ["Ana Tester"], "2": ["Anna Testes"]}), "")  # one is a letter further
        self.assertEqual(nearest("Ann Tester", {"1": ["Ana Tester"], "2": ["Anna Mester Q"]}), "1")

    def test_a_signature_line_with_half_a_bracket(self):
        for printed, key in {"Bea Sample Groep A)": "1", "Bea Sample (Groep A": "1", "Bea Sample (Groep A))": "1", "Bea Sample (Groep A)": "", "Bea Sample": "",
                             "Bea Samples (Groep": "", "Bea Sample (" + "x" * 60: "", "Eva Mocker Longname B)": "4"}.items():
            with self.subTest(printed):
                self.assertEqual(broken_bracket(printed, {**REGISTER, "5": ["Eva Mocker"]}), key)


class VerdictTests(SimpleTestCase):
    def verdict(self, signed, listed, unread=0, blocks=None, authors=None):
        """signed: per amendment its lines; a line is a name of the register, or (printed, status)."""
        def outcome_of(text):
            name = text.split(" (")[0].replace("Groep A)", "").strip()
            key = next((k for k, w in WORDS.items() if w == name), "")
            broken = text.count("(") != text.count(")")
            return {"status": "not-a-name" if broken else "matched" if key else "none", "person__key": None if broken else key or None, "reason": "why"}
        lines = [[(text, outcome_of(text)) for text in texts] for texts in signed]
        found = [("", name, ("unknown-key", "", "why") if name.startswith("?") else ("matched", key, "") if (key := next((k for k, w in WORDS.items() if w == " ".join(name.split(", "))), "")) else ("none", "", "why")) for name in listed]
        blocks = [SimpleNamespace(anchor=f"p1-{i}", text="\n".join(texts)) for i, texts in enumerate(signed, 1)] if blocks is None else blocks
        doc = SimpleNamespace(code_raw="56K0007002", number="002", filed_on=date(2025, 1, 1), snapshot=SimpleNamespace(sha256="0" * 64),
                              text=SimpleNamespace(blocks=SimpleNamespace(all=lambda: blocks)))
        with mock.patch.object(rules.outcome, "load_copy", return_value=page(*(listed if authors is None else authors)).encode("latin-1")):
            return rules.verdict(doc, lines, found, WORDS, REGISTER, unread)

    def test_a_name_nobody_has_is_shown_beside_the_nearest_and_joined_to_nobody(self):
        row = self.verdict([["Bea Sampel (Groep A)", "Dan Mocker (B)"]], ["Bea, Sample", "Dan, Mocker"])
        self.assertEqual((row.verdict, row.measure), (CONFLICT, 1))
        self.assertIn("The sheet signs “Bea Sampel (Groep A)”, a name nobody in the register has; the nearest is Bea Sample, whom the dossier page lists", row.summary)
        self.assertEqual([(p["source"], p["value"]) for p in row.detail["printed"]], [("amendment sheet", "Bea Sampel (Groep A)"), ("dossier page", "Bea, Sample")])
        self.assertIsNone(row.methods[0]["answer"])

    def test_a_person_that_only_one_source_names(self):
        row = self.verdict([["Bea Sample (Groep A)"]], ["Dan, Mocker"])
        self.assertEqual((row.verdict, row.measure, row.detail["only_signed"], row.detail["only_listed"]), (CONFLICT, 2, ["Bea Sample"], ["Dan Mocker"]))
        self.assertIn("Bea Sample signs and is not listed as author on the dossier page; Dan Mocker is listed as author on the dossier page and signs no amendment", row.summary)

    def test_a_misprint_of_the_page_is_told_from_the_name_the_sheet_signs(self):  # 56K1324003
        row = self.verdict([["Bea Sample (Groep A)", "Dan Mocker (B)"]], ["Bea, Sample", "Alfred, Mocker"])
        self.assertEqual(row.verdict, CONFLICT)
        self.assertIn("The dossier page lists “Alfred, Mocker”, a name nobody in the register has; Dan Mocker signs and is not listed", row.summary)
        self.assertEqual(self.verdict([["Bea Sample (Groep A)", "Dan Mocker (B)"]], ["Alfred, Mocker"]).verdict, UNANSWERED)  # two names too many: which is it?

    def test_a_signature_the_reader_missed_is_no_difference_of_the_sources(self):
        printed = [SimpleNamespace(anchor="p1-1", text="Bea Sample (Groep A)\nDan Mocker (B)")]
        row = self.verdict([["Bea Sample (Groep A)"]], ["Bea, Sample", "Dan, Mocker"], blocks=printed)
        self.assertEqual((row.verdict, row.detail["only_listed"]), (DISAGREE, ["Dan Mocker"]))

    def test_a_signature_printed_otherwise_keeps_the_check_from_saying_that_nobody_signs(self):
        for line in ("Dan Mokker (B)", "D. Mocker (B)", "Mocker Dan (B)", "De heer Dan Mocker (B)", "Bea Sample (Groep A)\tDan Mocker (B)", "Dan\nMocker (B)", "Dan Moc\u00adker (B)", "Dan Mokers (B)"):
            with self.subTest(line):
                printed = [SimpleNamespace(anchor="p1-1", text="Bea Sample (Groep A)\n" + line)]
                self.assertEqual(self.verdict([["Bea Sample (Groep A)"]], ["Bea, Sample", "Dan, Mocker"], blocks=printed).verdict, DISAGREE)
        self.assertEqual(self.verdict([["Bea Sample (Groep A)", "Dan Mokker B)"]], ["Bea, Sample", "Dan, Mocker"]).verdict, DISAGREE)  # a line taken for no name
        other = [SimpleNamespace(anchor="p1-1", text="Bea Sample (Groep A)\nDaan Mocker (B)\nvolgens Dan Mokker is dit zo")]
        register = {**REGISTER, "5": ["Daan Mocker"]}
        with mock.patch.dict(REGISTER, register):  # the name of another person is no signature of this one
            self.assertEqual(self.verdict([["Bea Sample (Groep A)"]], ["Bea, Sample", "Dan, Mocker"], blocks=other).verdict, CONFLICT)

    def test_a_name_both_sources_print_is_no_difference(self):
        self.assertEqual(self.verdict([["Bea Sampel (Groep A)"]], ["Bea, Sampel"]).verdict, UNANSWERED)
        self.assertEqual(self.verdict([["Bea Sampel (Groep A)", "Dan Mocker (B)"]], ["Bea, Sampel", "Cor, D'Example"]).measure, 2)

    def test_an_author_line_with_an_unknown_member_key_is_no_misprint(self):
        self.assertEqual(self.verdict([["Bea Sample (Groep A)"]], ["?Bea, Sample"]).verdict, UNANSWERED)

    def test_a_sheet_without_a_signature_line_is_not_compared(self):
        self.assertEqual(self.verdict([[]], ["Dan, Mocker"]).verdict, UNANSWERED)

    def test_a_name_printed_as_a_signature_under_an_amendment_that_was_not_read(self):  # 56K1280045
        printed = [SimpleNamespace(anchor="p1-1", text="Bea Sample (Groep A)"), SimpleNamespace(anchor="p2-1", text="Dan Mocker (B)")]
        row = self.verdict([["Bea Sample (Groep A)"], []], ["Bea, Sample"], unread=1, blocks=printed)
        self.assertEqual((row.verdict, row.detail["reason_class"], row.detail["not_read"]), (UNANSWERED, "signatures-incomplete", ["Dan Mocker"]))
        self.assertEqual(self.verdict([["Bea Sample (Groep A)"], []], ["Bea, Sample"], blocks=printed).verdict, AGREE)

    def test_a_misprint_beside_the_right_name(self):  # 56K0272002
        row = self.verdict([["Bea Sampel (Groep A)"], ["Bea Sample (Groep A)"]], ["Bea, Sample"])
        self.assertIn("the nearest is Bea Sample, whom the dossier page lists and who also signs under that name", row.summary)

    def test_a_page_the_search_reads_otherwise_is_no_difference_of_the_sources(self):
        row = self.verdict([["Bea Sample (Groep A)"]], ["Bea, Sample", "Dan, Mocker"], authors=["Bea, Sample"])
        self.assertEqual(row.verdict, DISAGREE)

    def test_only_an_amendment_that_was_not_read_leaves_a_hole(self):  # 56K1113002
        signed, listed = [["Bea Sample (Groep A)"], []], ["Bea, Sample", "Dan, Mocker"]
        self.assertEqual(self.verdict(signed, listed).verdict, CONFLICT)
        row = self.verdict(signed, listed, unread=1)
        self.assertEqual((row.verdict, row.detail["reason_class"]), (UNANSWERED, "signatures-incomplete"))
        self.assertEqual(self.verdict(signed, ["Bea, Sample"], unread=1).verdict, AGREE)

    def test_half_a_bracket_does_not_hide_a_signature(self):  # 56K1093006
        self.assertEqual(self.verdict([["Bea Sample Groep A)", "Dan Mocker (B)"]], ["Bea, Sample", "Dan, Mocker"]).verdict, AGREE)
