"""Passages whose font gives no letters are stored as not text, never as "(cid:N)" (fix item PDF-6).

The builder's CODED_FONT is what Word-made annexes hold: a Type0 font with no ToUnicode map whose glyph numbers mean
nothing outside the file. embedded_font() embeds a TrueType program of made-up outlines and no character map, as Word
embeds Wingdings and Calibri subsets.
"""
import hashlib
import struct
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from legislation import pdfglyphs
from legislation.pdftext import PdfTextError, extract_blocks

from .pdf_builder import CODED_FONT, Font, declared, embedded_font, pdf, show, truetype, turned, width

REASON = "the font of this passage gives no letters (font Calibri)"
BEFORE = "De Kamer van volksvertegenwoordigers heeft het ontwerp aangenomen."
AFTER = "Het ontwerp wordt aan de Koning ter bekrachtiging voorgelegd."
CODE_GLYPHS = (90, 47, 4, 381, 396, 410, 87, 258)
DUTCH = ["De Kamer heeft het ontwerp van de wet", "aangenomen en aan de Senaat gezonden",
         "De minister zegt dat de wet niet voor", "het einde van het jaar in werking treedt",
         "De commissie heeft de artikelen van het", "ontwerp met de stemmen aangenomen."]
FRENCH = ["La Chambre a adopté le projet de loi et", "il est transmis au Sénat pour un examen",
          "Le ministre dit que la loi ne sera pas", "en vigueur avant la fin de cette année",
          "La commission a adopté les articles du", "projet de loi avec toutes les voix."]


def coded(x, y, glyphs=CODE_GLYPHS, font=b"F2") -> bytes:
    """Operators that show glyphs of a font by their numbers, 10 pt, with the first at (x, y from the top)."""
    return b"BT /%s 10 Tf 1 0 0 1 %d %d Tm <%s> Tj ET\n" % (font, x, 842 - y, "".join(f"{g:04X}" for g in glyphs).encode())


def outline(seed: int) -> bytes:
    """The data of a simple glyph with one contour; `seed` makes the outlines differ."""
    return struct.pack(">hhhhh", 1, 0, 0, 500, 500) + bytes([seed] * 6)


def extract(items, **kwargs):
    kwargs.setdefault("fonts", {"F2": CODED_FONT})
    return extract_blocks(pdf([items], **kwargs))[1]


def texts(blocks):
    return [(b.role, b.text) for b in blocks]



class NotTextBlockTests(SimpleTestCase):
    def test_coded_lines_are_one_block_of_role_not_text_with_the_reason(self):
        blocks = extract([(50, 100, BEFORE), coded(50, 150), coded(50, 163), coded(50, 176), (50, 230, AFTER)])
        self.assertEqual(texts(blocks), [("body", BEFORE), ("not-text", REASON), ("body", AFTER)])
        gap = blocks[1]
        self.assertEqual((gap.language, gap.x0), ("und", 50.0))
        self.assertTrue(140 < gap.top < 150 and 176 <= gap.bottom < 182, (gap.top, gap.bottom))
        self.assertFalse(any("(cid:" in b.text or "\ufffd" in b.text for b in blocks))

    def test_coded_paragraphs_under_each_other_make_one_area(self):
        blocks = extract([(50, 100, BEFORE), coded(50, 150), coded(50, 250), coded(50, 350), (50, 430, AFTER)])
        self.assertEqual([b.role for b in blocks], ["body", "not-text", "body"])

    def test_text_between_two_coded_passages_stays_between_them(self):
        blocks = extract([coded(50, 100), (50, 150, BEFORE), coded(50, 200)])
        self.assertEqual([b.role for b in blocks], ["not-text", "body", "not-text"])

    def test_coded_words_with_spaces_between_them_are_one_area(self):
        blocks = extract([(50, 100, BEFORE), coded(50, 150, (90, 47)), coded(63, 150, (4, 381)), coded(76, 150, (396,))])
        self.assertEqual([b.role for b in blocks], ["body", "not-text"])
        self.assertEqual((blocks[1].x0, blocks[1].x1), (50.0, 81.0))

    def test_coded_text_in_two_columns_is_an_area_for_each(self):
        left = [coded(50, 150 + 13 * n) for n in range(6)]
        right = [coded(320, 150 + 13 * n) for n in range(6)]
        blocks = extract([(50, 100, BEFORE)] + left + right)
        self.assertEqual([b.role for b in blocks], ["body", "not-text", "not-text"])

    def test_every_font_of_the_area_is_named_without_its_subset_tag(self):
        bold = CODED_FONT.replace("JTEJOL+Calibri", "ZZZZZZ+Calibri-Bold")
        items = [coded(50, 100), coded(50, 113, font=b"F3"), coded(50, 126)]
        blocks = extract(items, fonts={"F2": CODED_FONT, "F3": bold})
        self.assertEqual(texts(blocks), [("not-text", "the font of this passage gives no letters (font Calibri, Calibri-Bold)")])

    def test_a_gap_within_a_line_is_marked_in_it_and_its_area_is_stored(self):
        x = 50 + width("De wet over ")
        items = [(50, 100, "De wet over "), coded(x, 100, (90, 47, 4)), (x + 15 + width(" "), 100, "van 3 mei is aangenomen.")]
        blocks = extract(items)
        self.assertEqual(texts(blocks), [("body", "De wet over \ufffd van 3 mei is aangenomen."), ("not-text", REASON)])
        gap = blocks[1]
        self.assertTrue(abs(gap.x0 - x) <= 0.2 and abs(gap.x1 - (x + 15)) <= 0.2, (gap.x0, gap.x1))

    def test_a_dash_beside_coded_text_is_part_of_what_cannot_be_read(self):
        blocks = extract([(50, 100, BEFORE), (50, 150, "-"), coded(60, 150)])
        self.assertEqual(texts(blocks), [("body", BEFORE), ("not-text", REASON)])

    def test_an_area_holds_no_readable_letter(self):
        # two gaps with a readable word between them are two areas
        items = [coded(50, 100, (90,)), (58, 100, "wet"), coded(78, 100, (47,)), (50, 150, BEFORE)]
        blocks = extract(items)
        areas = [b for b in blocks if b.role == "not-text"]
        self.assertEqual(len(areas), 2)
        self.assertTrue(all(not (a.x0 <= 66 <= a.x1) for a in areas), [(a.x0, a.x1) for a in areas])

    def test_a_document_whose_text_is_all_coded_is_stored_not_refused_as_a_scan(self):
        blocks = extract([coded(50, 100), coded(50, 113), coded(50, 126)])
        self.assertEqual(texts(blocks), [("not-text", REASON)])

    def test_a_few_glyphs_without_letters_are_no_text_layer(self):
        # one stray glyph on a scanned page, or only a header or footer, is not the text of a document
        for items in ([coded(50, 100, (90,))], [coded(50, 820, CODE_GLYPHS * 4)]):
            with self.assertRaisesRegex(PdfTextError, "no text layer"):
                extract(items)

    def test_an_area_in_a_column_takes_the_language_of_that_column(self):
        dutch = [(50, 100 + 13 * n, line) for n, line in enumerate(DUTCH)]
        french = [(320, 100 + 13 * n, line) for n, line in enumerate(FRENCH)]
        french[3] = coded(320, 139)
        blocks = extract(dutch + french)
        self.assertEqual([(b.role, b.language) for b in blocks if b.role == "not-text"], [("not-text", "fr")])
        self.assertEqual({b.language for b in blocks if b.role == "body"}, {"nl", "fr"})

    def test_an_area_across_the_page_has_no_language(self):
        blocks = extract([(50, 100, BEFORE), coded(50, 150), (50, 200, AFTER)])
        self.assertEqual([b.language for b in blocks if b.role == "not-text"], ["und"])

    def test_a_turned_coded_line_keeps_its_area_on_the_page(self):
        turned_code = b"BT /F2 10 Tf 0 1 -1 0 300 300 Tm <005A002F0004> Tj ET\n"
        blocks = extract([(50, 100, BEFORE), turned_code])
        gap = blocks[-1]
        self.assertEqual((gap.role, gap.rotation), ("not-text", 90))
        self.assertTrue(gap.bottom - gap.top > gap.x1 - gap.x0, (gap.x0, gap.top, gap.x1, gap.bottom))
        self.assertTrue(abs(gap.bottom - 542) <= 0.2, gap.bottom)

    def test_the_text_a_pdf_declares_for_a_coded_glyph_is_used_first(self):
        blocks = extract([(50, 100, BEFORE), declared("Koning", coded(50, 150, (90, 47, 4, 381, 396, 410)))])
        self.assertEqual(texts(blocks), [("body", BEFORE), ("body", "Koning")])

    def test_a_coded_line_in_the_page_margin_is_marked_as_one_of_the_margin(self):
        blocks = extract([(50, 300, BEFORE), coded(50, 820)])
        self.assertEqual(texts(blocks), [("body", BEFORE), ("not-text", REASON)])
        self.assertEqual([b.margin for b in blocks], [False, True])

    def test_an_area_of_the_margin_is_not_joined_to_one_of_the_body(self):
        blocks = extract([coded(50, 20), (50, 100, BEFORE), coded(50, 700), coded(50, 820)])
        self.assertEqual([(b.role, b.margin) for b in blocks], [("body", False), ("not-text", False), ("not-text", True), ("not-text", True)])

    def test_a_gap_in_a_page_header_lies_in_the_margin(self):
        items = [(50, 20, "De wet over"), coded(50 + width("De wet over "), 20, (90, 47, 4)), (50, 300, BEFORE)]
        blocks = extract(items)
        self.assertEqual([(b.role, b.margin) for b in blocks], [("body", False), ("running", False), ("not-text", True)])


class GlyphTests(SimpleTestCase):
    """What an embedded TrueType program still tells about a glyph without a letter."""

    GLYPHS = (outline(0), b"", outline(2), outline(3))  # .notdef, a space, a sign, another sign

    def read(self, items, name="ABCDEF+Calibri"):
        return extract(items, fonts={"F2": embedded_font(self.GLYPHS, name)})

    def test_a_glyph_without_an_outline_is_a_space(self):
        x = 50 + width("Deze")
        blocks = self.read([(50, 100, "Deze"), coded(x, 100, (1,)), (x + 5, 100, "wet regelt een aangelegenheid.")])
        self.assertEqual(texts(blocks), [("body", "Deze wet regelt een aangelegenheid.")])

    def test_a_glyph_with_an_outline_in_a_text_font_stays_not_text(self):
        blocks = self.read([(50, 100, BEFORE), coded(50, 150, (2, 3))])
        self.assertEqual(texts(blocks), [("body", BEFORE), ("not-text", REASON)])

    def test_a_wingdings_outline_takes_the_character_of_its_code(self):
        known = {hashlib.sha256(outline(2)).hexdigest(): ("wingdings", 0xD8)}
        with mock.patch.dict(pdfglyphs.OUTLINES, known):
            blocks = self.read([coded(50, 100, (2,)), (60, 100, BEFORE)], name="ABCDEF+Wingdings-Regular")
        self.assertEqual(texts(blocks), [("body", "\u2192 " + BEFORE)])

    def test_an_unknown_wingdings_outline_stays_not_text(self):
        blocks = self.read([(50, 100, BEFORE), coded(50, 150, (3,))], name="ABCDEF+Wingdings-Regular")
        self.assertEqual(texts(blocks), [("body", BEFORE), ("not-text", "the font of this passage gives no letters (font Wingdings-Regular)")])

    def test_a_known_outline_is_known_whatever_its_font_is_called(self):  # producers call subsets "CIDFont+F3"
        known = {hashlib.sha256(outline(2)).hexdigest(): ("wingdings", 0xA7)}
        with mock.patch.dict(pdfglyphs.OUTLINES, known):
            blocks = self.read([coded(50, 100, (2,)), (60, 100, BEFORE)], name="CIDFont+F3")
        self.assertEqual(texts(blocks), [("body", "\u2022 " + BEFORE)])

    def test_a_symbol_fonts_private_use_code_is_read_by_the_published_table(self):
        self.assertEqual(pdfglyphs.character("\uf0a7", "ABCDEF+Wingdings", None, None, 0), "\u2022")
        self.assertEqual(pdfglyphs.character("\uf0fe", "Wingdings-Regular", None, None, 0), "\u2611")
        self.assertEqual(pdfglyphs.character("\uf0b7", "SymbolMT", None, None, 0), "\u2022")
        self.assertEqual(pdfglyphs.character("\uf02d", "SymbolMT", None, None, 0), "\u2212")
        self.assertEqual(pdfglyphs.character("\uf0a7", "ABCDEF+Calibri", SimpleNamespace(), None, 7), "(cid:7)")
        self.assertEqual(pdfglyphs.character("\uf0a7", "Wingdings2", SimpleNamespace(), None, 7), "(cid:7)")  # another table
        self.assertEqual(pdfglyphs.character("a", "Wingdings", SimpleNamespace(), None, 0), "a")

    def named(self, names, glyphs, *items):
        font = embedded_font(glyphs, "ABCDEF+Calibri", names)
        return texts(extract([(50, 100, BEFORE), coded(50, 150, *items), (50, 200, AFTER)], fonts={"F2": font}))

    def test_private_codes_are_not_text(self):
        # glyph 1 draws nothing: a space, whatever its code
        names = {1: "\uf020", 2: "\uf065", 3: "\uf06e"}
        self.assertEqual(self.named(names, self.GLYPHS, (2, 3, 1, 3, 2)), [("body", BEFORE), ("not-text", REASON), ("body", AFTER)])

    def test_a_table_that_names_a_space_for_glyphs_that_draw_is_no_table(self):
        names = {1: "n", 2: " ", 3: "a"}
        self.assertEqual(self.named(names, self.GLYPHS, (3, 2, 1, 3, 3)), [("body", BEFORE), ("not-text", REASON), ("body", AFTER)])

    def test_a_space_whose_outline_encloses_nothing_is_a_space(self):
        flat = struct.pack(">hhhhh", 1, 0, 0, 0, 0) + bytes(6)
        stale = struct.pack(">hhhhh", 0, 0, 0, 500, 500)  # no contour, and a box left from another glyph
        for glyph in (flat, stale):
            self.assertEqual(self.named({2: "\u2009", 3: "a"}, (outline(0), b"", glyph, outline(3)), (3, 2, 3)),
                             [("body", BEFORE), ("body", "a a"), ("body", AFTER)])

    def test_a_private_code_without_ink_is_a_space(self):
        flat = struct.pack(">hhhhh", 1, 0, 0, 0, 0) + bytes(6)
        font = SimpleNamespace(outlines=(pdfglyphs.TrueType(truetype([outline(0), flat])), None), false_table=False)
        self.assertEqual(pdfglyphs.character("\uf065", "ABCDEF+Calibri", font, None, 1), " ")
        self.assertEqual(pdfglyphs.character("\uf020", "ABCDEF+Calibri", SimpleNamespace(), None, 1), " ")  # no outlines to look at

    def test_no_glyph_and_control_characters_are_no_evidence_of_a_false_table(self):
        for names in ({0: " ", 3: "a"}, {2: "\x1f", 3: "a"}, {2: "\x1c", 1: " ", 3: "a"}):
            with self.subTest(names=names):
                self.assertEqual(self.named(names, self.GLYPHS, (3, 3, 3))[1], ("body", "aaa"))

    def test_a_font_program_the_file_does_not_hold_leaves_the_text_readable(self):
        font = embedded_font(self.GLYPHS, "ABCDEF+Calibri", {3: "a"})
        broken = Font(str(font), (font.extra[0], font.extra[1].replace("{1}", "999 0 R"), font.extra[2]))
        blocks = extract([(50, 100, BEFORE), coded(50, 150, (3, 3))], fonts={"F2": broken})
        self.assertEqual(texts(blocks), [("body", BEFORE), ("body", "aa")])

    def test_one_odd_space_beside_true_ones_leaves_the_font_its_letters(self):
        names = {1: " ", 2: "\u202f", 3: "a"}
        self.assertEqual(self.named(names, self.GLYPHS, (3, 1, 3, 2, 3))[1][0], "body")

    def test_every_digest_names_a_code_of_its_table(self):
        for digest, (kind, code) in pdfglyphs.OUTLINES.items():
            self.assertEqual(len(digest), 64)
            self.assertIn(code, pdfglyphs._TABLES[kind])
        self.assertEqual(len(pdfglyphs.OUTLINES), len(pdfglyphs.WINGDINGS) + len(pdfglyphs.SYMBOL))

    def test_a_composite_glyph_is_known_by_its_parts_whatever_their_numbers(self):
        def composite(part):  # one part, byte arguments, no scale
            return struct.pack(">hhhhh", -1, 0, 0, 500, 500) + struct.pack(">HHbb", 0, part, 0, 0)

        first = pdfglyphs.TrueType(truetype([outline(0), outline(7), composite(1)]))
        second = pdfglyphs.TrueType(truetype([outline(0), b"", outline(7), composite(2)]))
        other = pdfglyphs.TrueType(truetype([outline(0), outline(8), composite(1)]))
        self.assertEqual(first.outline_digest(2), second.outline_digest(3))
        self.assertNotEqual(first.outline_digest(2), other.outline_digest(2))
        self.assertIsNone(pdfglyphs.TrueType(truetype([composite(0)])).outline_digest(0))  # a part of itself

    def test_a_program_that_cannot_be_read_is_refused(self):
        with self.assertRaises(ValueError):
            pdfglyphs.TrueType(b"\x00\x01\x00\x00 not a font")
