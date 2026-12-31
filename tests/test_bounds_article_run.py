"""The run of numbered articles starts at the headings of the first division, reads the decimal numbers of a code and ends
before the King's line however it is written (fix item BND-4). The comments name the documents each case stands for."""
from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import NoAnswer, Span

from .test_bounds_edges import CLOSING, COVER, TITLE, article, articles
from .test_stagefinder import blocks


def run(*rows, **options):
    return bounds.by_article_run(blocks(*rows), **options)


class FirstDivisionTests(SimpleTestCase):
    def starts(self, *headings, above=TITLE):
        """How many of the headings, given in Dutch or French, the text starts before; counted from the farthest one."""
        rows = [*COVER, *above, *[(5, "nl", text) for text in headings], *articles(5), *CLOSING]
        return run(*rows).start - len(COVER) - len(above)

    def test_the_text_starts_at_the_headings_of_the_first_division(self):
        for headings in (("HOOFDSTUK 1", "CHAPITRE 1ER", "Algemene bepaling", "Disposition générale"),
                         ("HOOFDSTUK I", "CHAPITRE IER", "Algemene bepaling", "Disposition générale"),
                         ("TITEL 1", "TITRE 1ER", "Algemeen", "Généralités", "HOOFDSTUK 1", "CHAPITRE 1ER"),
                         ("EERSTE BOEK", "LIVRE PREMIER", "Boek van de ondernemingen die in dit boek worden bedoeld", "Des entreprises"),
                         ("HOOFSTUK 1", "CHAPITRE 1ER"),  # misprinted, 56K0986001
                         ("AFDELING 1. ALGEMENE BEPALING", "SECTION 1RE. DISPOSITION GÉNÉRALE", "Eerste onderafdeling")):
            with self.subTest(headings=headings):
                self.assertEqual(self.starts(*headings), 0)

    def test_what_numbers_no_first_division_is_left_out(self):
        for text in ("Een titel zonder nummer", "HOOFDSTUK 2", "Wet van 1 januari 2025", "Loi du 1er mai 2024", "Bedrag van 1.5 miljoen", "Versie 1/2", "HOOFDSTUK 12"):
            with self.subTest(text=text):
                self.assertEqual(self.starts(text), 1)

    def test_a_type_heading_or_a_paragraph_stops_the_walk(self):
        self.assertEqual(self.starts("HOOFDSTUK 1", "WETSVOORSTEL"), 2)  # 56K0177001
        long = "Hoofdstuk 1 van de memorie van toelichting legt uit " + " ".join(f"woord{n}" for n in range(30))
        self.assertEqual(self.starts("HOOFDSTUK 1", long), 2)
        self.assertEqual(self.starts("HOOFDSTUK 1", long, "HOOFDSTUK 1"), 2)


class ClosingTests(SimpleTestCase):
    def ends(self, *closing):
        """How many blocks behind the last article the text goes on for."""
        rows = [*COVER, *TITLE, *articles(5)]
        return run(*rows, *[(6, "nl", text) for text in closing]).end - len(rows) + 1

    def test_the_kings_line_ends_the_text_with_or_without_its_comma(self):
        for text in ("Gegeven te Brussel, 18 mei 2026", "Gegeven te Brussel 18 januari 2026,", "Donné à Bruxelles le 18 janvier 2026.", "Gegeven te Brussel, op 17 november 2025.",
                     "Brussel, 12 juni 2025", "12 juni 2025"):
            with self.subTest(text=text):
                self.assertEqual(self.ends(text, "FILIP"), 0)

    def test_the_order_to_publish_the_law_is_no_part_of_it(self):  # 56K1766001
        self.assertEqual(self.ends("Kondigen deze wet af, bevelen dat zij met ’s Lands zegel wordt bekleed.", "Promulguons la présente loi, ordonnons qu’elle soit revêtue du sceau de l’État.",
                                   "Gegeven te Brussel, 18 mei 2026"), 0)

    def test_a_date_inside_a_sentence_and_the_closing_line_of_a_treaty_end_nothing(self):
        for text in ("Assentiment est donné à l’accord de coopération du 13 février 2024", "Deze wet treedt in werking op 1 januari 2026.", "Gedaan te Brussel op 15 mei 2023"):  # 56K0272001, 56K1660001
            with self.subTest(text=text):
                self.assertEqual(self.ends(text, "Gegeven te Brussel, 18 mei 2026"), 1)


class DecimalTests(SimpleTestCase):
    @staticmethod
    def code(*numbers):
        return [row for n in numbers for row in ((5, "nl", f"Art. {n}"), (5, "fr", f"Art. {n}"), (5, "nl", f"Bepaling {n} van het wetboek."), (5, "fr", f"Disposition {n} du code."))]

    def test_a_code_numbers_its_articles_by_book(self):  # 56K1399003, 56K1399007
        rows = [*COVER, *TITLE, *self.code("1.1", "1.2", "1.3", "2.1", "2.2"), *CLOSING]
        self.assertEqual(run(*rows), Span(5, 24))

    def test_a_decimal_number_is_never_article_1_of_a_bill_with_articles_of_its_own(self):
        self.assertIsNone(bounds.article_number("Art. 1.12"))
        self.assertIsNone(bounds.article_number("Art. 1.1. Dit wetboek"))
        rows = [*COVER, *TITLE, *article(5, 1, 100), *self.code("1.1", "1.2"), *article(5, 2, 200), *CLOSING]
        self.assertEqual(run(*rows), Span(5, 20))

    def test_a_missing_article_or_book_ends_the_run(self):
        for numbers in (("1.1", "1.3"), ("1.1", "3.1"), ("1.1", "2.2")):
            with self.subTest(numbers=numbers):
                self.assertEqual({r.at for r in bounds.article_runs(blocks(*self.code(*numbers)), "nl")}, {(1, 1)})
        with self.assertRaises(NoAnswer):
            run(*self.code("1.2", "1.3"), *CLOSING)


class RangeBelowTheAddressTests(SimpleTestCase):
    def test_below_the_address_a_long_reworded_paragraph_may_be_the_first(self):  # 56K0931001
        same = [(3, "nl", f"{n}. vraagt de federale regering werk te maken van maatregel {n * 7} uit het verslag;") for n in range(1, 8)]
        new = (3, "nl", "A. gelet op " + " ".join(f"woord{n}" for n in range(40)))
        for above, first in ((3, "nl", "De Kamer van volksvertegenwoordigers,"), 1), ((3, "nl", " ".join(f"memorie{n}" for n in range(40))), 2):
            with self.subTest(above=above[2][:20]):
                rows = [(3, "nl", "Een titel boven aan de pagina die nergens anders staat") if first == 2 else TITLE[0], above, new, *same]
                found = bounds.by_alignment(blocks(*rows), blocks(*same))
                self.assertEqual(found.first, (2, 3) if first == 1 else (3, 3))
