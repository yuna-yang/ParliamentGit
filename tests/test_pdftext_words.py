"""PDF-17 (pdftext-0.10): the letters of a row are measured against its own type, not against points."""
from django.test import SimpleTestCase

from .pdf_builder import sized, turned, width
from .test_pdftext_cells import lines

LEFT = ["Affectations en matière de frais", "Recettes courantes de la dotation", "Dépenses de fonctionnement du fonds"]
RIGHT = ["Programma van het ministerie", "Ontvangsten van de instelling", "Uitgaven voor het personeel"]


class RowTests(SimpleTestCase):
    def test_rows_of_small_type_closer_than_three_points(self):
        """56K1469001 p.98: 4 pt type, its rows 4.6 pt apart, a figure in between 2.3 pt from both."""
        items = [sized(60, 100 + 4.6 * i, text, 4) for i, text in enumerate([*LEFT, *RIGHT])]
        items += [sized(250, 102.3 + 4.6 * i, str(1200 + i), 4) for i in range(6)]
        found = lines(*items)
        for text in [*LEFT, *RIGHT]:
            self.assertIn(text, " ".join(found), found)

    def test_rows_linked_by_the_cells_beside_them(self):
        """56K0714003 p.101: the heads of two rows 11 pt apart, and cells at every height between them."""
        items = [sized(60, 100, LEFT[0], 5.5), sized(62, 111, LEFT[1], 5.5)]
        items += [sized(250 + 60 * i, 102.2 + 2.2 * i, str(1200 + i), 5.5) for i in range(4)]
        found = lines(*items)
        for text in LEFT[:2]:
            self.assertTrue(any(text in cell for cell in found), found)

    def test_a_capital_before_small_capitals_stays_in_its_word(self):
        """56K1641001 p.170, 56K0296001 p.4: "DAMES" with a taller D on the same baseline."""
        for size in (6, 10, 14):
            with self.subTest(size=size):
                items, x = [], 60
                for text, share in (("D", 1), ("AMES EN ", .6), ("H", 1), ("EREN", .6)):
                    items.append(sized(x, 100, text, size * share))
                    x += width(text, size * share)
                self.assertEqual(lines(*items, sized(60, 100 + 1.3 * size, LEFT[0], size)), ["DAMES EN HEREN", LEFT[0]])

    def test_a_raised_or_lowered_sign_stays_in_its_word(self):
        """A footnote's number, an exponent, an ordinal, a formula, in small type and in the type of the text."""
        for size in (5, 7, 10):
            for base, sign, rise in (("artikel", "12", .35), ("m", "2", .4), ("1", "er", .3), ("CO", "2", -.15)):
                with self.subTest(size=size, sign=base + sign):
                    x = 60 + width("De prijs per " + base) * size / 10
                    found = lines(sized(60, 100, "De prijs per " + base, size), sized(x, 100 - rise * size, sign, .6 * size),
                                  sized(60, 100 + 1.2 * size, LEFT[0], size), sized(60, 100 - 1.2 * size, LEFT[1], size))
                    self.assertIn("De prijs per " + base + sign, found)
