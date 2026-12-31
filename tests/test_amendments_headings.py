"""The number line over an amendment, as the sheets print and misprint it (amendments-0.5, plan item AMD-2).

Each test rebuilds, with invented wording, a layout seen on a real sheet of legislature 56; the sheet is named in the test.
"""
from django.test import SimpleTestCase

from legislation.amendments import _heading, read_sheet

from .test_amendment_reader import Sheet, plain_rows


def headed(nl, fr, number=1):
    return (nl, fr), *plain_rows(number)[1:]


def read(sheet):
    return read_sheet(sheet.blocks)


class HeadingLineTests(SimpleTestCase):
    def test_who_tables_an_amendment_is_read_with_or_without_a_preposition(self):
        for line, expected in {
            "Nr. 12 van de heer Tester": ("nl", 12, "de heer Tester"),
            "N° 12 de M. Tester": ("fr", 12, "M. Tester"),
            "N° 3 d’Ann Tester et consorts": ("fr", 3, "Ann Tester et consorts"),
            "Nr. 1 mevrouw Tester c.s.": ("nl", 1, "mevrouw Tester c.s."),  # 56K1127002
            "Nr. 2 mevrouw Tester en de heer Prob": ("nl", 2, "mevrouw Tester en de heer Prob"),  # 56K1481002
            "Nr. 10 de heren Tester en Prob": ("nl", 10, "de heren Tester en Prob"),  # 56K1378029
            "N° 17 MM. Tester, Mock et Prob": ("fr", 17, "MM. Tester, Mock et Prob"),  # 56K0853008
            "N° 32 Mmes Tester et Mock et M. Prob": ("fr", 32, "Mmes Tester et Mock et M. Prob"),  # 56K0300008
            "N° 30 Tester et consorts": ("fr", 30, "Tester et consorts"),  # 56K1378029
            "Nr. 6. van de heer Tester c.s.": ("nl", 6, "de heer Tester c.s."),  # 56K0736003
            "N° 10 De Mme Tester": ("fr", 10, "Mme Tester"),  # 56K1518002
            "N° 31 De M. Tester et consorts": ("fr", 31, "M. Tester et consorts"),  # 56K1536005
            "N° 2 van mevrouw Tester et consorts": ("nl", 2, "mevrouw Tester et consorts"),  # 56K1907002
            "N° 30 De Smet et consorts": ("fr", 30, "De Smet et consorts"),  # "De" begins the name
            "Nr. 5 Van Hecke c.s.": ("nl", 5, "Van Hecke c.s."),
            "N° 3 DE MME TESTER": ("fr", 3, "MME TESTER"),
            "Nr. 4 van de regering": ("nl", 4, "de regering"),
            "N° 4 du gouvernement": ("fr", 4, "gouvernement"),
        }.items():
            self.assertEqual(_heading(line), expected, line)

    def test_what_is_no_heading(self):
        for line in ("nr. 6 van mevrouw Tester, dat terecht tot doel had",  # 56K0251006: a citation at the start of a line
                     "n° 98 de l’OIT sur le droit d’organisation", "nr. 20 van 20 juli 1970",
                     "No 1215/2012 du Parlement européen et du Conseil du", "N° 135/2015 du 1er octobre 2015 de la Cour constitutionnelle.",
                     "NR. 77.807/2-3 VAN 1 JULI 2025", "N° 6).", "No 79.166/1-3-16 du 13 avril 2026, les auteurs déposent un",
                     "Nr. 2. De Koning kan dit bepalen", "Nr. 2. Mevrouw Tester stelt dit ook voor.", "N° 2. Le gouvernement peut le faire", "N° 3. De plus, le texte", "N° 2. Du reste, le Roi peut le faire",
                     "N° 5 Artikel", "Nr. 12 van 3 mei 2026"):
            self.assertIsNone(_heading(line), line)


class HeadingOnASheetTests(SimpleTestCase):
    def test_a_citation_in_lower_case_stays_in_the_justification(self):
        am, = read(Sheet().rows(*plain_rows()[:-1], ("Dit volgt op amendement\nnr. 6 van mevrouw Tester, dat dit beoogt.", "Voir l’avis\nn° 10 du Service juridique."))).amendments
        self.assertEqual(am.not_read, "")
        self.assertIn("nr. 6 van mevrouw Tester", am.text("nl", "justification"))

    def test_the_text_of_a_column_tells_its_language_not_its_heading(self):
        for nl, fr in (("N° 1 de M. Tester", "N° 1 de M. Tester"),  # 56K1405010
                       ("Nr. 1 van de heer Tester", "Nr. 1 van de heer Tester"),  # 56K1550002
                       ("N° 1 de M. Tester", "Nr. 1 van de heer Tester")):  # 56K1182002
            am, = read(Sheet().rows(*headed(nl, fr))).amendments
            self.assertEqual(am.not_read, "")
            self.assertEqual((am.text("nl", "heading"), am.text("fr", "heading")), (nl, fr))
            self.assertEqual(am.text("nl", "justification"), "Omdat het beter is voor de wet.")
            self.assertEqual(am.text("fr", "justification"), "Parce que c’est mieux pour la loi.")

    def test_without_a_language_in_the_text_the_heading_tells(self):
        sheet = Sheet().rows(*((fr, nl) for nl, fr in plain_rows()))  # French left, as in legislature 55
        for b in sheet.blocks:
            b.language = "und"
        am, = read(sheet).amendments
        self.assertEqual((am.not_read, am.text("fr", "justification")), ("", "Parce que c’est mieux pour la loi."))

    def test_columns_that_print_different_numbers(self):  # 56K0743003: "Nr. 48" beside a second "N° 47"
        wrong = headed("Nr. 2 van de heer Tester", "N° 1 de M. Tester", 2)
        first, second, third = read(Sheet().rows(*plain_rows(1), *wrong, *plain_rows(3))).amendments
        self.assertEqual((first.not_read, third.not_read), ("", ""))
        self.assertEqual(second.not_read, "amendment 2 (fr): the French heading beside this one prints number 1")
        self.assertNotIn("Remplacer", second.text("fr", "instruction"))
        # The misprint in the left column, which is read first, and a number that no other heading prints.
        first, second = read(Sheet().rows(*plain_rows(1), *headed("Nr. 1 van de heer Tester", "N° 2 de M. Tester", 2))).amendments
        self.assertEqual((first.not_read, second.not_read), ("", "amendment 2 (nl): the Dutch heading beside this one prints number 1"))
        # Names across the middle under the misprinted pair sign the amendment whose heading is met for the first time.
        sheet = Sheet().rows(*plain_rows(1), ("Bob Mock (PS)", None), *headed("Nr. 2 van de heer Tester", "N° 1 de M. Tester")).single("Ann Mock (N-VA)", x=(200.0, 400.0))
        self.assertEqual([s[0] for s in read(sheet).amendments[0].signatures], ["Bob Mock (PS)"])
        # Two numbers exchanged: neither text can be given to one of the two.
        found = read(Sheet().rows(*plain_rows(1), *headed("Nr. 2 van de heer Tester", "N° 3 de M. Tester"), *headed("Nr. 3 van de heer Tester", "N° 2 de M. Tester"))).amendments
        self.assertEqual([bool(am.not_read) for am in found], [False, True, True])
        first, second, ninth = read(Sheet().rows(*plain_rows(1), *headed("Nr. 2 van de heer Tester", "N° 9 de M. Tester", 2))).amendments
        self.assertIn("the French heading beside this one prints number 9", second.not_read)
        self.assertIn("the Dutch heading beside this one prints number 2", ninth.not_read)

    def test_a_heading_met_twice_is_still_refused(self):
        first, second = read(Sheet().rows(*plain_rows(1), *plain_rows(2), *plain_rows(1))).amendments
        self.assertIn("two Dutch headings carry this number", first.not_read)
        self.assertIn("reads as a second Dutch heading of amendment 1", second.not_read)

    def test_retrait_is_a_withdrawal(self):  # 56K1378029 no. 38
        am, = read(Sheet().rows(*headed("Nr. 1 van de heer Tester\n(ingetrokken)", "N° 1 de M. Tester\n(retrait)"))).amendments
        self.assertEqual((am.not_read, am.withdrawn_printed), ("", {"nl": "(ingetrokken)", "fr": "(retrait)"}))

    def test_a_german_column_is_left_out_with_a_note(self):  # 56K1480003
        sheet, places = Sheet(), ((33.0, 203.0), (216.0, 386.0), (399.0, 569.0))
        german = ("Nr. 1 von Herr Tester", "Art. 3", "Den ersten Absatz ersetzen:", "“Der neue Text.”", "BEGRÜNDUNG", "Weil es besser ist.")
        for (nl, fr), de in zip(plain_rows(), german):
            sheet.band_of(*zip((nl, fr, de), places))
            for b, language in zip(sheet.blocks[-3:], ("nl", "fr", "de")):
                b.language = language
        found = read(sheet)
        am, = found.amendments
        self.assertEqual((am.not_read, am.text("fr", "proposed")), ("", "“Le texte nouveau de l’alinéa 1er.”"))
        self.assertEqual([n.message for n in found.notes], ["from p1-3 on, a third column in German stands beside the Dutch and French ones; it was not read"])
        self.assertNotIn("BEGRÜNDUNG", " ".join(p.text for p in am.parts))

    PLACES = ((33.0, 203.0), (216.0, 386.0), (399.0, 569.0))

    def three_languages(self):
        sheet, places = Sheet(), self.PLACES
        german = ("Nr. 1 von Herr Tester", "Art. 3", "Den ersten Absatz ersetzen:", "“Der neue Text.”", "BEGRÜNDUNG", "Weil es besser ist.")
        for (nl, fr), de in zip(plain_rows(), german):
            sheet.band_of(*zip((nl, fr, de), places))
            for b, language in zip(sheet.blocks[-3:], ("nl", "fr", "de")):
                b.language = language
        return sheet

    def test_what_the_third_column_holds_besides_german(self):
        am, = read(self.three_languages().single("Ann Tester (N-VA)\nBob Mock (PS", x=self.PLACES[2])).amendments
        self.assertIn("runs across both columns", am.not_read)  # it may be a signature
        sheet = self.three_languages().single("Dieser Absatz steht hier.", x=self.PLACES[2])
        sheet.blocks[-1].language, sheet.blocks[-1].page = "de", 2
        am, = read(sheet).amendments
        self.assertEqual((am.not_read, [n.key for n in am.notes]), ("", ["table-1"]))
        am, = read(self.three_languages().single("De minister van Justitie,\nAnn Example", x=self.PLACES[2])).amendments
        self.assertEqual((am.not_read, [s[0] for s in am.signatures]), ("", ["De minister van Justitie, Ann Example"]))

    def test_a_german_paragraph_that_stands_alone_is_left_out_too(self):
        sheet, places = self.three_languages(), self.PLACES
        sheet.single("Dieser Absatz steht nur hier.", x=places[2])
        sheet.band_of(("La fin du texte.", places[1]), ("Das Ende.", places[2]))
        sheet.single("Ann Tester (N-VA)", x=(399.0, 510.0))
        am, = read(sheet).amendments
        self.assertEqual((am.not_read, [s[0] for s in am.signatures]), ("", ["Ann Tester (N-VA)"]))
        self.assertEqual(am.text("fr", "justification"), "Parce que c’est mieux pour la loi.\n\nLa fin du texte.")
        self.assertEqual(am.text("nl", "justification"), "Omdat het beter is voor de wet.")

    def test_an_amendment_printed_the_other_way_round_is_not_read(self):
        sheet = Sheet().rows(*plain_rows(1), *((fr, nl) for nl, fr in (("Nr. 2 van de heer Tester", "N° 2 de M. Tester"), ("Art. 4", "Art. 4"),
                                                                       ("Artikel 4 weglaten.", "Supprimer l’article 4."))), *plain_rows(3))
        for b in sheet.blocks[12:18]:
            b.language = {"nl": "fr", "fr": "nl"}[b.language]
        first, second, third = read(sheet).amendments
        self.assertEqual((first.not_read, third.not_read), ("", ""))
        self.assertIn("the heading is not in Dutch, the language of its column on this sheet", second.not_read)

    def test_a_withdrawal_under_a_heading_in_the_other_language(self):
        am, = read(Sheet().rows(*headed("N° 1 de M. Tester\n(retiré)", "Nr. 1 van de heer Tester\n(ingetrokken)"))).amendments
        self.assertEqual((am.not_read, am.withdrawn_printed), ("", {"nl": "(retiré)", "fr": "(ingetrokken)"}))

    def test_a_lower_case_line_over_a_target_is_no_citation(self):
        for between, target in (((), "Art. 4"), ((("(ingetrokken)", "(retiré)"),), "Art. 4"), ((), "Opschrift")):
            am, = read(Sheet().rows(*plain_rows(), ("nr. 2 van de heer Mock", "n° 2 de M. Mock"), *between, (target, "Art. 4"), ("Artikel 4 weglaten.", "Supprimer l’article 4."))).amendments
            self.assertIn("looks like the heading of another amendment", am.not_read)
