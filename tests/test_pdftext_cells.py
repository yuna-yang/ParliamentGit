"""PDF-15 (pdftext-0.10): columns and cells that were stored joined into one line."""
import io

import pdfplumber
from django.test import SimpleTestCase

from legislation.pdftext import drawn_boxes, extract_blocks, painted_page

from .pdf_builder import pdf

PROSE = ["De minister licht de bepalingen van het ontwerp toe en wijst", "op de gevolgen die zij hebben voor de gemeenten en voor de",
         "diensten die de aanvragen van de burgers moeten behandelen", "binnen de termijn van dertig dagen die de wet hun daarvoor", "oplegt en die niet verlengd kan worden zonder akkoord."]


def line(x, top, bottom, width=0.5, colour="0 G"):
    return b"q %s %g w %g %g m %g %g l S Q\n" % (colour.encode(), width, x, 842 - top, x, 842 - bottom)


def blocks(*items):
    found = extract_blocks(pdf([list(items)]))[1]
    return [[cell for line in b.text.split("\n") for cell in line.split("\t")] for b in found if b.role == "body"]


def lines(*items):
    return [cell for block in blocks(*items) for cell in block]


class RuledCellTests(SimpleTestCase):
    def prose(self, top=300):
        return [(60, top + 12 * i, text) for i, text in enumerate(PROSE)]

    def test_the_words_of_one_row_are_parted_by_a_drawn_rule(self):
        """56K0484001 p.15: a table row alone among lines that take no gutter."""
        row = [(60, 200, "Korte beschrijving van het ontwerp"), (235, 200, "Afdeling 4 van het besluit")]
        for rules in ([line(228, 188, 206)], [line(228, 188, 197), line(228, 197, 206)],  # whole, and piece by piece
                      [b"q 0 G .5 w 55 636 173 18 re S 228 636 200 18 re S Q\n"]):  # the sides of drawn boxes
            with self.subTest(rules=rules):
                found = lines(*rules, *row, *self.prose())
                self.assertIn("Korte beschrijving van het ontwerp", found)
                self.assertIn("Afdeling 4 van het besluit", found)
                self.assertTrue(set(PROSE) <= set(found))
        self.assertIn("Korte beschrijving van het ontwerp Afdeling 4 van het besluit", lines(row[0], (217, 200, row[1][2]), *self.prose()))

    def test_a_rule_that_is_not_seen_parts_nothing(self):
        """56K1574001 p.16: the middle line of the page under a sheet painted over it."""
        x = 60 + 98  # in a word space of the first line
        for name, items in {"covered": [line(x, 100, 700), b"q 1 g 0 0 595 842 re f Q\n"], "white": [line(x, 100, 700, colour="1 G")],
                            "grey on grey": [b"q .9 g 50 400 500 200 re f Q\n", line(x, 295, 355, colour=".9 G")]}.items():
            with self.subTest(name):
                self.assertEqual(lines(*items, *self.prose()), PROSE)

    def test_a_rule_over_a_sheet_is_seen(self):
        with pdfplumber.open(io.BytesIO(pdf([[b"q 1 g 0 0 595 842 re f Q\n", line(200, 100, 160)]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            (x0, top, x1, bottom), = drawn_boxes(page)
        self.assertEqual([round(v, 1) for v in ((x0 + x1) / 2, top, bottom)], [200, 100, 160])

    def test_a_rule_covered_in_part_is_seen_beside_the_cover(self):
        with pdfplumber.open(io.BytesIO(pdf([[line(200, 100, 160), b"q 1 g 100 712 200 100 re f Q\n"]]))) as doc:
            page, _ = painted_page(doc, doc.pages[0])
            (_, top, _, bottom), = drawn_boxes(page)
        self.assertEqual((round(top), round(bottom)), (130, 160))

    def test_a_short_upright_sign_parts_no_line(self):
        """The "|" of a form, drawn as a line."""
        self.assertEqual(lines((60, 200, "Positieve impact"), line(140, 192, 201), (146, 200, "Geen impact"), *self.prose())[0], "Positieve impact Geen impact")

    def test_wrapped_cells_between_rules_are_read_cell_by_cell(self):
        found = blocks(line(228, 188, 230), (60, 200, "Korte beschrijving"), (60, 212, "van het ontwerp"), (235, 200, "Afdeling 4 van"), (235, 212, "het besluit"), *self.prose())
        self.assertEqual(found[:2], [["Korte beschrijving", "van het ontwerp"], ["Afdeling 4 van", "het besluit"]])
