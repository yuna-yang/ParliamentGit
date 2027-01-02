"""The headings of an amendment sheet as the check "amendment-numbers" counts them (heading-count-0.4, plan items HDG-1 and HDG-2).

The lines are of the forms the sheets of legislature 56 print, with invented names; the sheet is named beside each.
"""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import pdfwords, sheets
from crosscheck.models import AGREE, CONFLICT, DISAGREE
from crosscheck.rules import sheets as rules
from legislation.models import AmendmentPart, SheetReading

from .test_crosscheck import Base


class HeadingFormTests(SimpleTestCase):
    def test_a_heading_is_known_by_its_number_and_who_tables_the_amendment(self):
        for line, language, number in (
            ("Nr. 3 van de heer Tester", "nl", 3),
            ("N° 3 de M. Tester", "fr", 3),
            ("N°\xa086\u200a\u200cde M.\xa0Tester et Mme\xa0Prob", "fr", 86),  # 56K1342012: a hair space and a sign without a width
            ("Nr.\xa050\u200a\u200a\u200c van de heren Tester en Prob", "nl", 50),  # 56K1470010
            ("N°\xa0 84 van de dames Tester en Prob en de ", "nl", 84),  # 56K1280045
            ("Nr. 1 de M. Van Tester", "fr", 1),  # 56K0392002: "Nr." over French words
            ("N° 1 van de heer Van Tester", "nl", 1),
            ("Nr. 6. van de heer Tester c.s.", "nl", 6),  # 56K0736003
            ("Nr. 1 mevrouw Tester c.s.", "nl", 1),  # 56K1127002
            ("Nr. 10 de heren Tester en Prob", "nl", 10),  # 56K1378029: "de" is Dutch here
            ("N° 32 Mmes Tester et Prob et M. Mock", "fr", 32),  # 56K0300008
            ("N° 30 Tester et consorts", "fr", 30),  # 56K1378029
            ("N° 2 van mevrouw Tester et consorts", "nl", 2),  # 56K1907002
            ("N° 2 de M Tester", "fr", 2),  # 56K0524003
            ("N° 3 de MM Tester et Van Prob", "fr", 3),  # 56K1574002
            ("Nr. 4 van van de heer Tester", "nl", 4),
            ("Nr. 4 van meneer Tester", "nl", 4),
            ("Nr. 5 van de regering", "nl", 5),
            ("N° 5 du gouvernement", "fr", 5),
            ("N° 7 d’Ann Tester", "fr", 7),
            ("N 3 de M. Tester", "fr", 3),
            ("Nr° 2 de Mmes Tester et Prob", "fr", 2),
            ("N° 3\u200cde M. Tester", "fr", 3),
            ("Nr.\xa012\ufffc van de regering", "nl", 12),  # 56K0963005: a sign that draws nothing, as the second reading writes it
            ("N°\xa03 du\ufffc gouvernement", "fr", 3),  # 56K0914005
            ("Nr.\xa07 van\ufffc mevrouw\ufffc Tester\ufffc c.s.", "nl", 7),  # 56K1205005
        ):
            with self.subTest(line=line):
                self.assertEqual([(h.language, h.number) for h in sheets.headings([line])], [(language, number)])

    def test_a_sign_that_draws_nothing_makes_no_heading_of_a_reference_and_is_not_shown(self):
        self.assertEqual(sheets.headings(["nr. 6\ufffc van mevrouw Tester", "Nr. 38\ufffc van 27 juli 1967"]), [])
        self.assertEqual(sheets.headings(["Nr. 7 van\ufffc de\ufffc regering"])[0].text, "Nr. 7 van de regering")

    def test_a_sign_that_draws_nothing_in_the_place_of_a_space_is_one(self):
        for heading, language in (("Nr. 7 van mevrouw Tester", "nl"), ("N° 7 de M. Tester", "fr")):
            for i in (i for i, ch in enumerate(heading) if ch == " "):
                with self.subTest(place=i):
                    found = sheets.headings([f"{heading[:i]}\ufffc{heading[i + 1:]}"])
                    self.assertEqual([(h.language, h.number) for h in found], [(language, 7)])

    def test_a_sign_that_draws_nothing_is_left_out_wherever_it_stands_in_a_heading(self):
        for heading, language in (("Nr. 12 van de heer Tester c.s.", "nl"), ("N° 12 de M. d’Prob et consorts", "fr")):
            for i in range(len(heading) + 1):  # before, inside and after the number, in the title and in the name
                with self.subTest(place=i):
                    found = sheets.headings([f"{heading[:i]}\ufffc{heading[i:]}"])
                    self.assertEqual([(h.language, h.number, h.text) for h in found], [(language, 12, heading)])

    def test_a_reference_at_the_start_of_a_line_is_no_heading(self):
        for line in (
            "nr. 6 van mevrouw Tester, dat terecht tot doel had ",  # 56K0251006
            "nr. 3 van mevr. Tester c.s., Parl. St., 56-0654/003, pp. 4-5).",  # 56K1244003
            "n° 98 de l’OIT sur le droit d’organisation et de négociation ",  # 56K1378031
            "n° 10 du Service juridique de la Chambre.",  # 56K1665005
            "nr. 17 van de Juridische Dienst van de Kamer.",  # 56K1780004
            "nr. 38 van 27 juli 1967 houdende inrichting",
            "N° 38 du 27 juillet 1967 organisant le statut",
            "Nr. 38 van 27 juli 1967",
            "N° 190 de l’OIT",
            "Nr. 12 Het opschrift vervangen",
            "Nr. 2. Mevrouw Tester meent dat",
            "N 13 M",  # the marks of page sides (56K0714003 prints "N 13 S")
            "N 5 mm",
        ):
            with self.subTest(line=line):
                self.assertEqual(sheets.headings([line]), [])

    def test_the_heading_of_a_column_in_the_other_language_is_the_second_of_two_on_a_page(self):
        def moved(*pages):
            return [(h.number, h.language, h.page) for h in sheets.one_language(sheets.headings(list(pages)))]

        self.assertEqual(moved("N° 9 de M. Tester\nN° 9 de M. Tester"), [(9, "fr", 1)])
        self.assertEqual(moved("Nr. 9 van de heer Tester\nN° 9 de M. Tester"), [])
        self.assertEqual(moved("N° 9 de M. Tester", "N° 9 de M. Tester"), [])  # on two pages: not side by side
        self.assertEqual(moved("N° 9 de M. Tester\nN° 9 de M. Tester\nNr. 9 van de heer Tester"), [])  # three
        self.assertEqual(moved("N° 9 de M. Tester"), [])


class VerdictTests(SimpleTestCase):
    reading = SimpleNamespace(refused="", reader_version="amendments-test", document=SimpleNamespace(
        code_raw="56K0007002", text=SimpleNamespace(second_copy_page=None, snapshot=SimpleNamespace(sha256="0" * 64))))
    BESIDE = [[2, "Nr. 2 van de heer Tester", "fr", 1]]

    def verdict(self, pages, numbers, beside=(), single=()):
        with mock.patch.object(rules.outcome, "load_copy", return_value=b""), mock.patch.object(pdfwords, "read_pages", return_value=pages):
            return rules.verdict(self.reading, list(numbers), list(beside), list(single))

    def test_one_language_in_both_columns_counts_for_both_and_the_row_says_so(self):
        """56K1405010 prints "N° 99 de M. De Witte" over its Dutch column too."""
        row = self.verdict(["N° 1 de M. Tester\nN° 1 de M. Tester", "Nr. 2 van de heer Tester\nN° 2 de M. Tester"], [1, 2])
        self.assertEqual(row.verdict, AGREE)
        self.assertEqual([m["answer"]["numbers"] for m in row.methods], [[1, 2]] * 3)
        self.assertEqual(row.summary, "Three counts give the same 2 amendment number(s). The sheet prints the heading of amendment 1 in French in both columns (page 1): “N° 1 de M. Tester” and “N° 1 de M. Tester”.")
        self.assertEqual(row.detail, {"misprinted_headings": [{"number": 1, "page": 1, "language": "fr", "printed": ["N° 1 de M. Tester"] * 2}]})

    def test_two_headings_in_one_column_do_not_count_for_the_other(self):
        """The French column prints 5 twice, the second for amendment 6; no Dutch heading is found and 6 is lost."""
        row = self.verdict(["N° 5 de M. Tester\nN° 5 de M. Tester"], [5], single=[5])
        self.assertEqual(row.verdict, DISAGREE)
        self.assertNotIn("both columns", row.summary)

    def test_every_pair_of_different_numbers_is_named(self):
        nl, fr = "Nr. {} van de heer Tester".format, "N° {} de M. Tester".format
        for name, pages, numbers, beside, values in (
            ("exchanged", [f"{nl(1)}\n{fr(2)}", f"{nl(2)}\n{fr(1)}"], [1, 2], [[1, nl(1), "fr", 2], [1, fr(1), "nl", 2], [2, nl(2), "fr", 1], [2, fr(2), "nl", 1]], ["1, 2", "2, 1"]),
            ("neither number elsewhere", [f"{nl(1)}\n{fr(1)}", f"{nl(2)}\n{fr(3)}"], [1, 2, 3], [[2, nl(2), "fr", 3], [3, fr(3), "nl", 2]], ["2", "3"]),
            ("all on one page", [f"{nl(1)}\n{fr(1)}\n{nl(2)}\n{fr(1)}"], [1, 2], [[2, nl(2), "fr", 1]], ["2", "1"]),
            ("beside a heading in one language", [f"{fr(1)}\n{fr(1)}", f"{nl(2)}\n{fr(2)}", f"{nl(3)}\n{fr(2)}"], [1, 2, 3], [[3, nl(3), "fr", 2]], ["3", "2"]),
        ):
            with self.subTest(name):
                row = self.verdict(pages, numbers, beside)
                self.assertEqual((row.verdict, [p["value"] for p in row.detail.get("printed", [])]), (CONFLICT, values), row.summary)
                self.assertEqual("in French in both columns" in row.summary, name.startswith("beside"))

    def test_a_number_the_reader_does_not_have_is_still_a_disagreement(self):
        row = self.verdict(["N° 1 de M. Tester\nN° 1 de M. Tester"], [])
        self.assertEqual((row.verdict, row.measure), (DISAGREE, 1))

    def test_columns_with_different_numbers_are_sources_that_differ(self):
        """56K0743003: "Nr. 48" beside "N° 47", a page after amendment 47."""
        row = self.verdict(["Nr. 1 van de heer Tester\nN° 1 de M. Tester", "Nr. 2 van de heer Tester\nN° 1 de M. Tester"], [1, 2], self.BESIDE)
        self.assertEqual((row.verdict, row.measure), (CONFLICT, 1))
        self.assertEqual([(p["source"], p["value"], p["place"]) for p in row.detail["printed"]],
                         [("Dutch column", "2", "the heading of the amendment on page 2"), ("French column", "1", "the heading of the amendment on page 2")])
        self.assertIn("The French heading beside amendment 2 prints number 1.", row.summary)

    def test_the_sources_do_not_differ_unless_both_readings_give_both_numbers(self):
        one, two = "Nr. 1 van de heer Tester\nN° 1 de M. Tester", "Nr. 2 van de heer Tester\nN° 1 de M. Tester"
        for name, pages, numbers, beside in (
            ("the reader found no difference", [one, two], [1, 2], []),
            ("the counter finds the right number", [one, "Nr. 2 van de heer Tester\nN° 3 de M. Tester"], [1, 2], self.BESIDE),
            ("the two headings stand on two pages", [one, "Nr. 2 van de heer Tester", "N° 1 de M. Tester"], [1, 2], self.BESIDE),
            ("another number is missing besides", [one, two, "Nr. 3 van de heer Tester"], [1, 2], self.BESIDE),
            ("the heading of the reader is not stored", [one, two], [1, 2], [[2, "", "fr", 1]]),
        ):
            with self.subTest(name):
                self.assertEqual(self.verdict(pages, numbers, beside).verdict, DISAGREE)


class StoredReasonTests(Base):
    def test_the_reason_the_reader_stores_is_the_one_this_check_reads(self):
        """The reader's own words are read here: a change of them must fail a test, not empty the list."""
        from legislation.amendments import read_sheet

        from .test_amendment_reader import Sheet, plain_rows
        found = read_sheet(Sheet().rows(*plain_rows(1), ("Nr. 2 van de heer Tester", "N° 1 de M. Tester"), *plain_rows(2)[1:]).blocks)
        reason = next(am.not_read for am in found.amendments if am.number == 2)
        self.assertEqual(rules._BESIDE.findall(reason), [("French", "1")], reason)
        self.load(sheets_too=True)
        doc = SheetReading.objects.get(document__number="002").document
        am = doc.amendments.get(number=2)
        am.not_read = reason
        am.save()
        self.assertTrue(AmendmentPart.objects.filter(amendment=am, role="heading", language="nl").exists())
        self.assertEqual(rules.one_sided(doc), [])
        am.parts.filter(role="heading", language="fr").delete()
        self.assertEqual(rules.one_sided(doc), [2])
        self.assertEqual(rules.differing(doc), [[2, "Nr. 2 van de heer Tester", "fr", 1]])
