"""PDF-2 (pdftext-0.4): sideways text is read in its own reading direction.

A landscape table printed on a portrait page has its letters turned 90 degrees counter-clockwise (56K0651001 pp.8-14,
the electoral cantons). pdfplumber reads turned letters top to bottom and the line step grouped them by their height on
the page, so the words came out backwards ("TNASOPMOC" for "COMPOSANT", "mlasleiV" for "Vielsalm") and words of
different cells were joined ("SENUMMOC NAV NOTNAKSEIK"). The letters of a
page are now split by the direction of their matrix; each turned set is read upright in its own frame and its blocks
follow the page's upright blocks."""
import io

from django.test import SimpleTestCase

from legislation.pdftext import EXTRACTOR_VERSION, extract_blocks

from .pdf_builder import pdf, show, turned

BODY = [(50, 300, "Het artikel wordt aangevuld met een lid, luidende als volgt in de tekst."),
        (50, 313, "De tekst van het ontwerp wordt niet gewijzigd door de Kamer van volksvertegenwoordigers."),
        (50, 326, "Le texte du projet n'est pas modifié par la Chambre des représentants de Belgique.")]
HEAD = [(48, 36, "DOC 56 0651/001"), (520, 36, "9")]
# A table in the reading frame of the turned text: a heading, then two columns of four rows (fx, fy, text).
TABLE = [(60, 100, "CANTON ELECTORAL KIESKANTON")] + [
    (fx, 130 + 13 * row, text) for row, (left, right) in enumerate(
        [("Vielsalm", "Gouvy"), ("Neufchateau", "Libramont-Chevigny"), ("Bouillon", "Paliseul"), ("Virton", "Meix-devant-Virton")])
    for fx, text in ((60, left), (400, right))]


def blocks_of(raw):
    return extract_blocks(raw)[1]


def upright(blocks):
    return [(b.page, b.band, b.column, b.columns, b.language, b.role, b.text, b.x0, b.top, b.x1, b.bottom)
            for b in blocks if b.rotation == 0]


def page_chars(raw):
    import pdfplumber

    with pdfplumber.open(io.BytesIO(raw)) as doc:
        return [dict(c) for c in doc.pages[0].chars]


class SidewaysTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(EXTRACTOR_VERSION, "pdftext-0.4")

    def test_a_turned_table_reads_in_its_own_direction_in_rows_and_columns(self):
        for turn in (90, 180, 270):
            for via in ("Tm", "cm"):
                with self.subTest(turn=turn, via=via):
                    blocks = blocks_of(pdf([BODY + HEAD + [turned(turn, fx, fy, t, via) for fx, fy, t in TABLE]]))
                    sideways = [b for b in blocks if b.rotation]
                    self.assertEqual({b.rotation for b in sideways}, {turn})
                    self.assertEqual([(b.columns, b.column, b.text) for b in sideways], [
                        (1, 0, "CANTON ELECTORAL KIESKANTON"),
                        (2, 0, "Vielsalm\nNeufchateau\nBouillon\nVirton"),
                        (2, 1, "Gouvy\nLibramont-Chevigny\nPaliseul\nMeix-devant-Virton")])
                    self.assertTrue(all(b.role == "body" for b in sideways))

    def test_the_upright_text_of_the_page_is_unchanged_and_comes_first(self):
        alone = blocks_of(pdf([BODY + HEAD]))
        for turn in (90, 180, 270):
            with self.subTest(turn=turn):
                blocks = blocks_of(pdf([BODY + HEAD + [turned(turn, fx, fy, t) for fx, fy, t in TABLE]]))
                self.assertEqual(upright(blocks), upright(alone))
                first = next(i for i, b in enumerate(blocks) if b.rotation)
                self.assertTrue(all(b.rotation for b in blocks[first:]))
                # bands go on after the upright ones (the page header and footer included): one numbering per page
                self.assertGreater(min(b.band for b in blocks[first:]), max(b.band for b in blocks[:first]))

    def test_the_turned_blocks_come_before_the_next_page(self):
        blocks = blocks_of(pdf([BODY + [turned(90, fx, fy, t) for fx, fy, t in TABLE], BODY]))
        self.assertEqual([(b.page, bool(b.rotation)) for b in blocks], [(1, False)] + [(1, True)] * 3 + [(2, False)])

    def test_a_turned_label_in_the_margin_leaves_the_body_unchanged(self):
        """A running label printed sideways in the margin, level with the body: its letters were mixed into the
        body's lines by their height on the page."""
        alone = blocks_of(pdf([BODY + HEAD]))
        for turn, fy in ((90, 30), (270, 560)):
            with self.subTest(turn=turn):
                label = turned(turn, 842 - 340 if turn == 90 else 290, fy, "Ter informatie bijgevoegd")
                blocks = blocks_of(pdf([BODY + HEAD + [label]]))
                self.assertEqual(upright(blocks), upright(alone))
                self.assertEqual([(b.rotation, b.role, b.text) for b in blocks if b.rotation], [(turn, "body", "Ter informatie bijgevoegd")])

    def test_turned_text_at_the_edge_of_the_sheet_is_body(self):
        """The header and footer of the printed sheet are upright. A landscape table runs to within 30 pt of the
        page's side (56K0530004: "- Geraamde betalingen 12.306 185 12.491" at x0 = 549), which is the margin of its
        turned frame: such rows stay body, and so is a title repeated at the other side."""
        for turn in (90, 180, 270):
            with self.subTest(turn=turn):
                edge = 595 - 30 if turn != 180 else 842 - 30
                rows = [turned(turn, 60, 20, "Inkomsten - Recettes")] + [turned(turn, fx, fy, t) for fx, fy, t in TABLE] + [
                    turned(turn, 60, edge, "Geraamde betalingen 12.306 185 12.491")]
                sideways = [b for b in blocks_of(pdf([BODY + HEAD + rows])) if b.rotation]
                self.assertEqual({b.role for b in sideways}, {"body"})
                texts = [line for b in sideways for line in b.text.split("\n")]
                self.assertIn("Inkomsten - Recettes", texts)
                self.assertIn("Geraamde betalingen 12.306 185 12.491", texts)

    def test_a_turned_block_keeps_its_place_on_the_page(self):
        """The box stored is where the letters are on the page, not in the turned frame: the amendment reader compares
        x0 and x1 with the middle of the page."""
        for turn in (90, 180, 270):
            with self.subTest(turn=turn):
                raw = pdf([BODY + [turned(turn, 200, 150, "Bijlage bij het wetsontwerp")]])
                (block,) = [b for b in blocks_of(raw) if b.rotation]
                chars = [c for c in page_chars(raw) if c["matrix"][0] <= 0 or c["matrix"][1] != 0]  # the turned letters
                self.assertEqual((block.x0, block.top, block.x1, block.bottom),
                                 (round(min(c["x0"] for c in chars), 1), round(min(c["top"] for c in chars), 1),
                                  round(max(c["x1"] for c in chars), 1), round(max(c["bottom"] for c in chars), 1)))
                tall = block.bottom - block.top > block.x1 - block.x0
                self.assertEqual(tall, turn != 180)

    def test_slanted_and_mirrored_letters_stay_with_the_upright_text(self):
        """An italic font slants its letters through the matrix (c is not 0) and stays upright. A mirrored letter
        (negative determinant) is read as before: legislature 56 has none, and its direction is not a quarter turn of
        upright text."""
        italic = b"BT /F1 10 Tf 1 0 0.2 1 50 450 Tm (Schuin gedrukte tekst) Tj ET\n"
        mirrored = b"BT /F1 10 Tf 0 1 1 0 300 450 Tm (Spiegel) Tj ET\n"
        blocks = blocks_of(pdf([BODY + [italic, mirrored]]))
        self.assertEqual({b.rotation for b in blocks}, {0})
        self.assertIn("Schuin gedrukte tekst", [b.text for b in blocks])

    def test_a_page_without_turned_letters_reads_as_before(self):
        raw = pdf([BODY + HEAD + [show(50, 400, "Een gewone regel tekst op de pagina.")]])
        self.assertEqual({b.rotation for b in blocks_of(raw)}, {0})
