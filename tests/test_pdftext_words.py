"""PDF-17 (pdftext-0.10): the letters of a row are measured against its own type and spacing, not against points."""
import random
import time

from django.test import SimpleTestCase

from legislation.pdftext import _lines, _words

from .pdf_builder import sized, width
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

    def test_a_sign_goes_with_the_letters_beside_it(self):
        """56K1094001 p.24: the apostrophe of "l'avant-projet", of a taller font than the small capitals around it, stands
        at the height of the line in the other column too."""
        x = 320
        items = [sized(60, 99.4, "Strekking van het voorontwerp van wet", 9)]
        for text, size in (("Port\u00e9e de l", 6.3), ("'", 9), ("avant", 6.3), ("-", 9), ("projet", 6.3)):
            items.append(sized(x, 100, text, size))
            x += width(text, size)
        items += [sized(at, 130 + 12 * i, text, 9) for i in range(6) for at, text in ((60, LEFT[i % 3]), (320, RIGHT[i % 3]))]
        self.assertIn("Port\u00e9e de l'avant-projet", lines(*items))

    def test_a_sign_printed_into_its_neighbours(self):
        """56K0597001 p.38: the apostrophe stands over the edge of the letters beside it, and its top is that of the line in
        the other column; read there, the word became "lavant' "."""
        foot, small, x = 100, 6.3, 320
        left = row(60, foot, "Strekking van het voorontwerp", 9)
        letters = row(x, foot - .6, "Examen de l", small)
        x = letters[-1]["x1"]
        sign = row(x - .9, foot, "'", 9)
        letters += [*sign, *row(x + .3, foot - .6, "avant", small)]
        self.assertIn("l'avant", [w["text"] for w in _words([*left, *letters])])

    def test_letters_side_by_side_go_to_one_row(self):
        """56K1156001 p.26: text beside small capitals, with a footnote's number close to the end of a word."""
        capitals = row(60, 99.4, "Strekking van het voorontwerp van wet", 6.3)
        text = row(capitals[-1]["x1"] + 6, 100, "2018/958", 9)
        number = row(text[-1]["x1"] + .9, 96, "2", 5.8)
        self.assertIn("2018/9582", [w["text"] for w in _words([*capitals, *text, *number])])

    def test_small_rows_whose_words_stand_over_each_other(self):
        """56K1469001 p.98: two rows of 5 pt type 2.4 pt apart."""
        words = _words([*row(60, 100, "Kredieten april", 5), *row(70, 102.4, "basis voor juni", 5)])
        self.assertEqual(sorted(w["text"] for w in words), ["Kredieten", "april", "basis", "juni", "voor"])

    def test_a_lowered_sign_does_not_reach_for_the_next_line(self):
        """56K1225001 p.35: "CO2" in 5 pt type, a line of 7 pt type close under it in the column beside."""
        formula = [*row(60, 100, "CO", 5), *row(60 + width("CO", 5), 100.7, "2", 3.4)]
        words = _words([*formula, *row(80, 100, "per jaar", 5), *row(200, 105, "Electric Arc", 7.2)])
        self.assertEqual([[w["text"] for w in line] for line in _lines(words)], [["CO2", "per", "jaar"], ["Electric", "Arc"]])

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


def row(x, foot, text, size):
    """The letters of a line of type, as pdfplumber gives them."""
    out = []
    for c in text:
        right = x + width(c, size)
        out.append({"text": c, "x0": x, "x1": right, "top": foot - size, "bottom": foot, "doctop": foot - size,
                    "upright": True, "fontname": "Helvetica", "size": size})
        x = right
    return out


class PhraseTests(SimpleTestCase):
    """Words of one size on two baselines do not mix in one phrase (fix item PDF-17)."""

    def rows(self, *items):
        words = _words([c for x, foot, text, size in items for c in row(x, foot, text, size)])
        return [" ".join(w["text"] for w in line) for line in _lines(words)]

    def test_a_text_box_that_begins_half_a_line_lower(self):
        """56K1144001 p.26: the box beside runs into the line."""
        found = self.rows((60, 110, "instrument, d'un", 10), (136, 114, "Eviter une perte", 10))
        self.assertEqual(found, ["instrument, d'un", "Eviter une perte"])

    def test_a_cell_near_the_one_before_may_stand_lower(self):
        """56K0530004 p.40: a code 2.6 points lower than the cell before it, 5.5 points to its right, in 6.5 pt type."""
        found = self.rows((60, 100, "Totalen 01.33.8", 6.5), (60 + width("Totalen 01.33.8", 6.5) + 5.5, 102.6, "33 8", 6.5))
        self.assertEqual(found, ["Totalen 01.33.8 33 8"])

    def test_cells_that_stand_apart_may_differ_in_height(self):
        """56K0714009 p.24: an amount stands a little lower than its label."""
        found = self.rows((60, 110, "Dotation au fonds", 10), (250, 114, "1 250", 10))
        self.assertEqual(found, ["Dotation au fonds 1 250"])


def tracked(x, y, text, by, size=10):
    """One line set with `by` points of extra space after each letter (the operator Tc)."""
    return b"BT %g Tc /F1 %g Tf 1 0 0 1 %g %g Tm (%s) Tj 0 Tc ET\n" % (by, size, x, 842 - y, text.encode("cp1252"))


class SpacingTests(SimpleTestCase):
    def test_letter_spaced_words(self):
        """56K1751001 p.76, 56K1119001 p.3: every letter 2 to 4 points from the next."""
        for by in (2.2, 3, 4.4):
            with self.subTest(by=by):
                self.assertEqual(lines(tracked(60, 100, "De algemene belasting op toegevoegde waarde", by)), ["De algemene belasting op toegevoegde waarde"])

    def test_tight_type(self):
        """56K1379001 p.186, 56K0448001 p.34: the boxes of the letters overlap, and so do those of two words."""
        self.assertEqual(lines(tracked(60, 100, "De algemene belasting op toegevoegde waarde", -1.5)), ["De algemene belasting op toegevoegde waarde"])

    def test_a_space_printed_on_a_letter_parts_no_word(self):
        """56K1821001 p.162: spaces printed where the next letter stands too."""
        for by in (0, -1.5):
            with self.subTest(by=by):
                found = lines(tracked(60, 100, "van de algemene belasting", by), *[tracked(x, 100, " ", by) for x in (72, 90, 101, 113, 125, 131)])
                self.assertEqual(found, ["van de algemene belasting"])

    def test_cells_near_each_other_in_small_type(self):
        """56K1550001 p.231, 56K0714003 p.23: 1.2 points of white in 5 pt type, no printed space."""
        x = 60 + width("Substituts") * .5 + 1.2
        self.assertEqual(lines(sized(60, 100, "Substituts", 5), sized(x, 100, "Greffiers", 5)), ["Substituts Greffiers"])

    def test_figures_in_narrow_columns_are_not_letter_spaced(self):
        """Cells of one figure each, 3 points apart."""
        items = [(60 + 9 * i, 360, str(i % 3)) for i in range(8)]
        found = lines(*[(60, 300 + 12 * i, text) for i, text in enumerate(LEFT)], *items)
        self.assertEqual(found, [*LEFT, "0 1 2 0 1 2 0 1"])

    def test_letter_spaced_type_beside_a_column_that_is_not(self):
        """56K1751001 p.76: the end of a letter-spaced line, with the tight line of the other column to its right."""
        sheet = [(x, 300 + 12 * i, text) for i in range(8) for x, text in ((60, LEFT[i % 3]), (320, RIGHT[i % 3]))]
        found = lines(*sheet[:4], tracked(60, 324, "begroting van de", 2.2), *sheet[5:])
        self.assertIn("begroting van de", found)

    def test_letters_that_touch_are_one_word_in_type_set_very_tight(self):
        """56K0448001 p.31: every letter overlaps the next by 2 points, but for one pair that just touches."""
        letters, x = [], 60
        for i, c in enumerate("DOCUMENTATION"):
            letters += row(x, 100, c, 10)
            x = letters[-1]["x1"] - (0 if i == 5 else 2)
        self.assertEqual([w["text"] for w in _words(letters)], ["DOCUMENTATION"])

    def test_marks_in_narrow_columns_are_no_word(self):
        """56K0448001 p.16: one letter a cell, at even distances wider than any letter-spacing."""
        marks = [c for i, mark in enumerate("XXXXX") for c in row(60 + 13 * i, 100, mark, 10)]
        self.assertEqual([w["text"] for w in _words(marks)], ["X"] * 5)

    def test_the_spacing_changes_within_a_line(self):
        """56K1379001 p.186: normal type, then type whose letters overlap; the space between two words is printed."""
        letters, x = [], 60
        for c in "van wet ":
            letters += row(x, 100, c, 10)
            x = letters[-1]["x1"]
        for word in ("om", "goed", "bedrag"):
            for c in word:
                letters += row(x, 100, c, 10)
                x = letters[-1]["x1"] - 3
            letters += row(x + 1, 100, " ", 10)
            x += 3 + .3
        self.assertEqual([w["text"] for w in _words(letters)], ["van", "wet", "om", "goed", "bedrag"])

    def test_a_long_row_of_figures_takes_no_time_of_its_square(self):
        letters = [{**row(60, 100, "1", 8)[0], "x0": 60 + 7 * i, "x1": 65 + 7 * i} for i in range(20000)]
        began = time.perf_counter()
        _words(letters)
        self.assertLess(time.perf_counter() - began, 10)

    def test_a_letter_spaced_date(self):
        """56K1856002 p.30: figures count as letter-spaced where the few letters beside them are."""
        found = lines(*[(60, 300 + 12 * i, text) for i, text in enumerate(LEFT)], tracked(60, 360, "10 Nov 26", 2.5))
        self.assertEqual(found, [*LEFT, "10 Nov 26"])

    def test_no_letter_is_lost(self):
        """Letters at any height, of any size, each in one word."""
        rng = random.Random(17)
        for _ in range(40):
            chars = []
            for i in range(120):
                x, top, size = rng.uniform(0, 400), rng.uniform(0, 30), rng.choice((4, 5.53, 7, 10.02))
                chars.append(dict(text=chr(97 + i % 26), x0=x, x1=x + size / 2, top=top, bottom=top + size, doctop=top, upright=True,
                                  fontname="F", size=size, height=size, width=size / 2))
            self.assertEqual(sorted("".join(w["text"] for w in _words(chars))), sorted(c["text"] for c in chars))
