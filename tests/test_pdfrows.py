"""PDF-14 (pdfium-text-0.3, text-rules-0.4): printed rows from PDFium's boxes, lines cut too often, word spaces."""
from django.test import SimpleTestCase

from crosscheck import pdfwords
from crosscheck.pdfrows import cuts, spaces, stands
from crosscheck.rules.text import other_language

from .pdf_builder import pdf, sized, turned, width, words_at

PLACE = (0, 0, 595, 842)
RULE = b"0 G .5 w %d %d m %d %d l S\n"  # x, y, x, y from the bottom


def rows(*items):
    return pdfwords.read_document(pdf([list(items)]))[0].rows


def cell(x, y, words, gaps):
    """The words of one line, with a gap of so many points after each but the last."""
    items = []
    for word, gap in zip(words, [*gaps, 0]):
        items.append((x, y, word))
        x += width(word) + gap
    return items


class StandsTests(SimpleTestCase):
    def test_a_line_drawn_in_pieces_out_of_order_stands(self):
        """56K1002001 p.88: a word of the line is drawn after the lines below it."""
        page = rows((50, 100, "De Kamer"), (50, 112, "Tweede regel"), (50 + width("De Kamer "), 100, "heeft aangenomen"))
        self.assertTrue(stands(page, "dekamerheeftaangenomen", (50, 98, 300, 110)))

    def test_a_line_over_a_drawn_rule_does_not_stand(self):
        x = 60 + width("De Kamer")
        page = rows((50, 100, "De Kamer"), (50, 112, "Tweede regel"), (x, 100, "heeft aangenomen"), RULE % (x - 4, 700, x - 4, 780))
        self.assertFalse(stands(page, "dekamerheeftaangenomen", (50, 98, 300, 110)))

    def test_a_line_over_a_column_gap_does_not_stand(self):
        left, right = ("Eerste", "Tweede", "Derde", "Vierde", "Vijfde"), ("artikel", "bijlage", "commissie", "dossier", "enquête")
        page = rows(*[(50, 100 + 12 * n, word) for n, word in enumerate(left)], *[(120, 100 + 12 * n, word) for n, word in enumerate(right)])
        self.assertFalse(stands(page, "derdecommissie", (50, 122, 300, 134)))
        self.assertTrue(stands(page, "commissie", (50, 122, 300, 134)))

    def test_a_code_stands_with_its_label(self):
        labels = ("Liste civile", "Dotation au Roi", "Frais de voyage", "Achat de biens", "Partie fixe")
        page = rows(*[(50, 100 + 12 * n, str(21 + n)) for n in range(5)], *[(70, 100 + 12 * n, label) for n, label in enumerate(labels)])
        self.assertTrue(stands(page, "23fraisdevoyage", (50, 122, 300, 134)))

    def test_a_line_set_sideways_stands(self):
        page = rows(turned(90, 200 + width("De Kamer "), 300, "heeft aangenomen"), turned(90, 200, 300, "De Kamer"))
        self.assertTrue(stands(page, "dekamerheeftaangenomen", PLACE))

    def test_a_gap_wider_than_a_word_space_joins_nothing_where_the_order_breaks_off(self):
        """Too few rows, or rows that all begin with the same word, show no column; the gap itself is no word space."""
        for right in (("artikel", "bijlage"), ("Art. 1", "Art. 2", "Art. 3", "Art. 4", "Art. 5")):
            with self.subTest(right):
                left = ("Eerste zin", "Tweede zin", "Derde zin", "Vierde zin", "Vijfde zin")[:len(right)]
                page = rows(*[(50, 100 + 12 * n, text) for n, text in enumerate(left)], *[(150, 100 + 12 * n, text) for n, text in enumerate(right)])
                self.assertFalse(stands(page, "tweedezin" + right[1].replace(". ", "").lower(), (50, 110, 300, 122)))

    def test_a_cell_painted_white_with_a_black_outline_has_rules(self):
        x = 60 + width("De Kamer")
        page = rows(b"q 1 g 0 G .5 w 40 700 %d 80 re B Q\n" % (x - 44), (50, 100, "De Kamer"), (50, 112, "Tweede regel"), (x, 100, "heeft aangenomen"))
        self.assertTrue(page[0].ruled(x - 10, x, 92, 100))

    def test_very_small_type_near_a_gap_ends_the_search(self):
        """A word no higher than a point was met again at each step."""
        page = rows(sized(150, 90, "noot", 1.5), *words_at(50, 100, ("Wijzigingen", "van", "Richtlijn")))
        self.assertEqual(cuts(page, ["wijzigingenvan", "richtlijn"]), [("van", "richtlijn")])
        page[0].column(1, 2)

    def test_a_line_elsewhere_on_the_page_does_not_answer(self):
        page = rows((50, 100, "De Kamer"), (50, 112, "Tweede regel"), (50 + width("De Kamer "), 100, "heeft aangenomen"))
        self.assertFalse(stands(page, "dekamerheeftaangenomen", (50, 400, 300, 410)))


class CutTests(SimpleTestCase):
    WORDS = ("Wijzigingen", "van", "Richtlijn")

    def test_a_justified_line_cut_at_a_stretched_space_counts(self):
        """56K1833001 p.79"""
        page = rows(*cell(50, 100, self.WORDS, (14, 14)))
        self.assertEqual(cuts(page, ["wijzigingenvan", "richtlijn"]), [("van", "richtlijn")])
        self.assertEqual(cuts(page, ["wijzigingenvanrichtlijn"]), [])

    def test_two_short_words_that_stand_together_elsewhere_hide_no_cut(self):
        page = rows(*words_at(50, 100, ("Gelet", "op", "de", "wet", "betreffende")), (50, 112, "De wet wordt opgeheven"))
        self.assertEqual(cuts(page, ["geletopde", "wetbetreffende", "dewetwordtopgeheven"]), [("de", "wet")])

    def test_a_line_cut_at_every_space_counts(self):
        page = rows(*words_at(50, 100, ("Volksgezondheid", "en", "Leefmilieu")))
        self.assertEqual(len(cuts(page, ["volksgezondheid", "en", "leefmilieu"])), 2)

    def test_a_cut_at_a_drawn_rule_is_right(self):
        x = 50 + width("Wijzigingen") + 14 + width("van") + 7
        page = rows(*cell(50, 100, self.WORDS, (14, 14)), RULE % (x, 700, x, 780))
        self.assertEqual(cuts(page, ["wijzigingenvan", "richtlijn"]), [])

    def test_a_cut_at_a_gap_wider_than_the_word_spaces_is_not_judged_wrong(self):
        page = rows(*cell(50, 100, self.WORDS, (3, 14)))
        self.assertEqual(cuts(page, ["wijzigingenvan", "richtlijn"]), [])

    def test_cells_as_far_apart_as_each_other_are_no_cut(self):
        """56K1038001 p.24: figures of a table row, stored cell by cell."""
        page = rows(*cell(50, 100, ("772 749 755", "93 365 367", "866 115 122"), (14, 14)))
        self.assertEqual(cuts(page, ["772749755", "93365367", "866115122"]), [])

    def test_a_cut_in_the_header_does_not_count(self):
        page = rows(*cell(50, 100, self.WORDS, (14, 14)))
        self.assertEqual(cuts(page, ["van", "richtlijn"], ["wijzigingenvanrichtlijn"]), [])

    def test_the_comparison_counts_it(self):
        page = pdfwords.read_document(pdf([cell(50, 100, self.WORDS, (14, 14))]))[0]
        count = pdfwords.compare_page(["Wijzigingen van", "Richtlijn"], page)
        self.assertEqual((count.only_stored, count.only_second, count.apart, count.cut), (0, 0, 0, 1))


class SpaceTests(SimpleTestCase):
    def test_two_printed_words_run_together(self):
        """56K1278001 p.100: a figure and the label beside it stored as one word."""
        page = rows(*words_at(50, 100, ("Totaal", "overheid")))
        self.assertEqual(spaces(page, [["totaaloverheid"]], 8), [("totaal", "overheid", True)])
        self.assertEqual(spaces(page, [["totaal", "overheid"]], 8), [])

    def test_a_printed_word_cut(self):
        page = rows((50, 100, "Volksgezondheid"))
        self.assertEqual(spaces(page, [["volks", "gezondheid"]], 8), [("volks", "gezondheid", False)])

    def test_a_figure_with_points_is_one_word(self):
        page = rows((50, 100, "van 11.986 medewerkers"))
        self.assertEqual(spaces(page, [["van", "11986", "medewerkers"]], 8), [])

    def test_scraps_of_letters_do_not_tell_where_a_word_ends(self):
        """56K1386001 p.23: text set wide apart, whose words PDFium itself cuts."""
        page = rows(*cell(50, 100, ("ver", "sl", "ag", "va", "n", "de"), (6, 6, 6, 6, 6)))
        self.assertEqual(spaces(page, [["verslag", "van", "de"]], 8), [])

    def test_letters_that_stand_twice_on_the_page_are_not_judged(self):
        page = rows((50, 100, "Volksgezondheid"), (50, 112, "Volksgezondheid"))
        self.assertEqual(spaces(page, [["volks", "gezondheid"]], 8), [])


class LanguageTests(SimpleTestCase):
    FRENCH = "La Chambre adopte la proposition de loi et le rapport de la commission"

    DUTCH = "Het woord wordt vervangen:"

    def test_a_column_in_the_words_of_the_other_language(self):
        self.assertEqual(other_language([(self.FRENCH, "nl", 50, 290)]), 1)
        self.assertEqual(other_language([(self.FRENCH, "fr", 50, 290)]), 0)
        self.assertEqual(other_language([(self.FRENCH, "und", 50, 290)]), 0)
        self.assertEqual(other_language([]), 0)

    def test_a_quotation_printed_in_both_columns_says_nothing(self):
        """56K0913001 p.68: one Dutch judgment in the Dutch and in the French column, its lines broken otherwise."""
        dutch = self.DUTCH + " " + self.DUTCH
        quoted = dutch.replace(" ", "\n", 3)
        self.assertEqual(other_language([(dutch * 5, "nl", 50, 290), (quoted * 5, "fr", 300, 540),
                                         ("Le mot est remplacé par la loi.", "fr", 300, 540)]), 0)
        self.assertEqual(other_language([(dutch, "fr", 50, 290), (quoted, "fr", 300, 540)]), 2)

    def test_a_column_with_one_sentence_of_its_own_beside_the_quotation(self):
        """56K1545001 p.30: "Le délégué déclare à cet égard ce qui suit:" over an answer printed in Dutch in both columns."""
        dutch = (self.DUTCH + " ") * 10
        quoted = dutch.replace(" ", "\n", 3)
        blocks = [(dutch, "nl", 50, 290), (quoted, "fr", 300, 540)]
        self.assertEqual(other_language([*blocks, ("Le délégué déclare ce qui suit:", "fr", 300, 540)]), 0)
        self.assertEqual(other_language([*blocks, ("N° 12 de M. De Maegd, par ce texte", "fr", 300, 540)]), 0)  # one word: "par"
        self.assertEqual(other_language([*blocks, (self.DUTCH * 5 + " “le”", "fr", 300, 540)]), 1)

    def test_one_text_on_both_halves_under_two_languages_is_wrong_in_one(self):
        """Nothing in the second column tells the language it is stored in: no column of its own that quotes."""
        dutch = self.DUTCH + " " + self.DUTCH
        self.assertEqual(other_language([(dutch, "nl", 50, 290), (dutch, "fr", 300, 540)]), 1)

    def test_a_column_that_quotes_the_other_language_is_not_contradicted(self):
        self.assertEqual(other_language([(self.DUTCH, "nl", 50, 290), (self.FRENCH, "nl", 50, 290)]), 0)

    def test_one_name_in_the_language_stored_does_not_hide_a_column(self):
        text = "Het woord wordt vervangen door het woord van de wet en niet door een ander. " * 5 + "De gemeente La Louvière."
        self.assertEqual(other_language([(text, "fr", 50, 290)]), 1)

    def test_each_half_of_the_page_is_judged_by_itself(self):
        self.assertEqual(other_language([(self.DUTCH, "nl", 50, 290), (self.FRENCH, "nl", 300, 540)]), 1)


class AreaTests(SimpleTestCase):
    def test_a_readable_letter_in_a_not_text_area_stays_in_its_line(self):
        """56K0717001 p.7"""
        page = pdfwords.read_document(pdf([[(50, 100, "Een regel van de tekst")]]), {1: [(80, 90, 90, 112)]})[0]
        self.assertLess(len(page.text), len(page.with_areas))
        count = pdfwords.compare_page(["Een regel van de tekst"], page, boxes=[PLACE], blocks=[("Een regel van de tekst", PLACE)])
        self.assertEqual((count.apart, count.only_second, count.readable_unstored), (0, 0, 0))
