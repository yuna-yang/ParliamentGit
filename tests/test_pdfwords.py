"""PDF-7: the check's own reading of a PDF (PDFium). What it leaves out as not painted, copies drawn on one spot, glyphs
without a Unicode value, the hyphen mark at a line end, different letters drawn on one spot, and the pdf-text rules that
leave coded passages and overlapping layers apart with no share tolerance.

Every file is built here (tests/pdf_builder.py); nothing is fetched and no official PDF is used.
"""
import struct
from datetime import datetime, timezone
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from crosscheck import outcome, pdfwords, sheets
from crosscheck.models import AGREE, DISAGREE, UNANSWERED
from crosscheck.rules import text as text_rules
from legislation.handlers import store_text
from legislation.models import DocumentText, TextBlock
from legislation.pdftext import extract_blocks
from sources import archive
from sources.models import Document, Dossier, SourceSnapshot

from .pdf_builder import CODED_FONT, Font, embedded_font, pdf

LINE = "Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet."

# For right-to-left characters the fonts must be embedded: PDFium drops such a character of a font that is not embedded
# unless a font of the machine has a shape for it, so the test's outcome would depend on the machine.
SQUARE = struct.pack(">hhhhhHH4B8h", 1, 0, 0, 400, 600, 3, 0, 1, 1, 1, 1, 0, 400, 0, -400, 0, 0, 600, 0)
EMBEDDED_CALIBRI = embedded_font([b""] + [SQUARE] * 1700, "JTEJOL+Calibri")  # no ToUnicode: gives no letters


def arabic_font() -> Font:
    """An embedded font that gives its one letter, the Arabic alef, as glyph 1."""
    font = embedded_font([b"", SQUARE], "ABCDEF+Arabic")
    cmap = (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap 1 begincodespacerange <0000> <FFFF> "
            b"endcodespacerange 1 beginbfchar <0001> <0627> endbfchar endcmap end end")
    stream = b"<< /Length %d >>\nstream\n" % len(cmap) + cmap + b"\nendstream"
    return Font(str(font).replace("/Identity-H", "/Identity-H /ToUnicode {3}"), (*font.extra, stream))


def ink(text: str) -> int:
    """The characters of a text that are not spaces: those the painted rules judge and count."""
    return len(text.replace(" ", ""))


def page_letters(raw: bytes, **kw) -> list[str]:
    return [pdfwords.letters(page.text) for page in pdfwords.read_document(raw, **kw)]


def unread_areas(blocks) -> list[tuple]:
    """The boxes of the blocks the first way stores as not read (kind "not-text")."""
    return [(b.x0, b.top, b.x1, b.bottom) for b in blocks if b.role == "not-text"]


def coded(x, y, glyphs=(90, 47, 4, 381, 396)) -> bytes:
    """A line in the font that gives no letters: glyph numbers, as Word's Calibri subsets hold them."""
    return b"BT /F2 10 Tf 1 0 0 1 %d %d Tm <%s> Tj ET\n" % (x, 842 - y, "".join(f"{g:04X}" for g in glyphs).encode())


class PaintedTests(SimpleTestCase):
    def test_letters_in_render_mode_3_and_outside_the_page_are_left_out(self):
        raw = pdf([[(50, 100, LINE), b"3 Tr\n", (50, 130, "Onzichtbare tekst die niemand ziet"), b"0 Tr\n", (-400, 160, "Tekst van de vorige bladzijde")]])
        page = pdfwords.read_document(raw)[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE))
        self.assertEqual((page.left_out["invisible"], page.left_out["off-page"]), (ink("Onzichtbare tekst die niemand ziet"), ink("Tekst van de vorige bladzijde")))

    def test_letters_outside_the_clip_are_left_out_in_the_page_and_in_a_form(self):
        form = b"q 0 0 200 100 re W n BT /F1 10 Tf 1 0 0 1 20 50 Tm (Binnen de vorm) Tj ET BT /F1 10 Tf 1 0 0 1 20 150 Tm (Buiten de vorm) Tj ET Q"
        raw = pdf([[b"q 1 0 0 1 100 300 cm /Fm Do Q\n",
                    b"q 50 700 200 50 re W n BT /F1 10 Tf 1 0 0 1 60 720 Tm (Binnen de pagina) Tj ET BT /F1 10 Tf 1 0 0 1 300 720 Tm (Buiten de pagina) Tj ET Q\n"]],
                  forms={"Fm": ((0, 0, 500, 500), form)})
        page = pdfwords.read_document(raw)[0]
        self.assertEqual(pdfwords.letters(page.text), "binnendevormbinnendepagina")
        self.assertEqual(page.left_out["not-painted"], ink("Buiten de vorm") + ink("Buiten de pagina"))

    def test_white_letters_count_only_where_something_else_lies_under_them(self):
        raw = pdf([[(50, 100, LINE),
                    b"1 g BT /F1 10 Tf 1 0 0 1 50 600 Tm (Wit op wit) Tj ET 0 g\n",
                    b"0 g 40 380 300 30 re f 1 g BT /F1 10 Tf 1 0 0 1 50 390 Tm (Wit op zwart) Tj ET 0 g\n",
                    b"0 G 20 w 40 322 m 400 322 l S 1 g BT /F1 10 Tf 1 0 0 1 50 318 Tm (Wit op een balk) Tj ET 0 g\n",
                    b"0 G 0.5 w 40 200 300 40 re S 1 g BT /F1 10 Tf 1 0 0 1 50 215 Tm (Wit in een kader) Tj ET 0 g\n"]])
        page = pdfwords.read_document(raw)[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE) + "witopzwartwitopeenbalk")
        self.assertEqual(page.left_out["not-painted"], ink("Wit op wit") + ink("Wit in een kader"))

    def test_a_letter_that_only_makes_the_clip_is_kept(self):
        # PDFium gives the clip of render mode 7 to the shape painted next: hiding the letters changes no pixel, so the
        # image cannot judge them. They are kept, as the first way keeps them.
        through = pdf([[b"7 Tr BT /F1 30 Tf 1 0 0 1 50 600 Tm (Verloop) Tj ET 0 Tr 0 0 1 rg 0 0 595 842 re f\n"]])
        self.assertEqual(page_letters(through), ["verloop"])

    def test_a_line_drawn_again_at_once_for_a_bold_effect_is_given_once_and_double_letters_stay(self):
        raw = pdf([[(50, 100, "Amendementen van de heer Hallo"), (50.4, 100.2, "Amendementen van de heer Hallo"), (50, 100, "Amendementen van de heer Hallo")]])
        self.assertEqual(page_letters(raw), ["amendementenvandeheerhallo"])

    def test_a_page_drawn_twice_whole_is_given_once(self):
        lines = [(50, 100 + 14 * n, f"Regel {n} van de bijlage die tweemaal is getekend") for n in range(20)]
        twice = pdfwords.read_document(pdf([lines + lines]))[0]
        self.assertEqual(pdfwords.letters(twice.text), page_letters(pdf([lines]))[0])
        self.assertEqual(twice.left_out["repeated"], sum(ink(text) for _, _, text in lines))

    def test_the_letters_of_a_ligature_are_neither_copies_nor_layers(self):
        # PDFium gives the glyph "ff" as two letters f with the same box, one after the other (56K1921001, 56K1821001)
        ligatures = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [128 /ff 129 /fi] >> >>"
        page = pdfwords.read_document(pdf([[b"BT /F3 10 Tf 1 0 0 1 50 700 Tm (e\x80ectief en \x81nanci\xebn) Tj ET\n"]], fonts={"F3": ligatures}))[0]
        self.assertEqual((pdfwords.letters(page.text), page.left_out, page.spots), ("effectiefenfinanciën", {}, ()))

    def test_glyphs_without_a_unicode_value_are_not_letters(self):
        page = pdfwords.read_document(pdf([[(50, 100, LINE), coded(50, 200), coded(50, 220)]], fonts={"F2": CODED_FONT}))[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE))
        self.assertEqual(page.coded, 10)

    def test_a_glyph_number_that_falls_on_a_right_to_left_letter_is_no_letter(self):
        # 56K1328001: the bullet of a Calibri-like font is glyph 1658, the number of an Arabic letter. PDFium's
        # right-to-left handling gives it, and the neutral characters beside it, without the mark "no Unicode value".
        page = pdfwords.read_document(pdf([[(50, 100, LINE), coded(50, 200, (1059, 1658, 1, 34, 40, 49))]], fonts={"F2": EMBEDDED_CALIBRI}))[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE))
        self.assertEqual(page.coded, 4)
        # alone on its page: the font's other glyphs without a value stand on another page of the file
        pages = pdfwords.read_document(pdf([[(50, 100, LINE), coded(50, 200, (1658,))], [coded(50, 200, (1059, 1060))]], fonts={"F2": EMBEDDED_CALIBRI}))
        self.assertEqual((pdfwords.letters(pages[0].text), pages[0].coded), (pdfwords.letters(LINE), 1))

    def test_a_right_to_left_letter_of_a_font_that_gives_its_letters_is_kept(self):
        page = pdfwords.read_document(pdf([[(50, 100, LINE), b"BT /F3 10 Tf 1 0 0 1 50 500 Tm <0001> Tj ET\n", coded(50, 600)]],
                                          fonts={"F2": EMBEDDED_CALIBRI, "F3": arabic_font()}))[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE) + "\u0627")

    def test_a_font_whose_spaces_draw_something_gives_no_letters(self):
        # the false table names a space for glyph 2 and an "n" for the empty glyph 1; page 2 alone would not show it
        for names, letters in (({1: "n", 2: " ", 3: "a"}, 0), ({1: " ", 2: "n", 3: "a"}, 7)):
            font = embedded_font((SQUARE, b"", SQUARE, SQUARE), "ABCDEF+Calibri", names)
            raw = pdf([[(50, 100, "Artikel"), coded(50, 150, (3, 2, 1, 3, 2))], [(50, 100, "Artikel"), coded(50, 150, (3, 3, 3))]], fonts={"F2": font})
            pages = pdfwords.read_document(raw)
            self.assertEqual(sum(len(pdfwords.letters(p.text)) for p in pages), 14 + letters)
            self.assertEqual(pages[1].coded, 0 if letters else 3)

    def test_a_true_font_keeps_its_letters_beside_a_false_one_of_the_same_name(self):
        false, true = (embedded_font((SQUARE, b"", SQUARE, last), "Calibri", names) for last, names in
                       ((SQUARE, {1: "n", 2: " ", 3: "a"}), (SQUARE + bytes(2), {1: " ", 2: "n", 3: "b"})))
        page = pdfwords.read_document(pdf([[coded(50, 150, (3, 2, 2, 3)), coded(50, 200, (3, 1, 3, 3)).replace(b"/F2", b"/F3")]],
                                          fonts={"F2": false, "F3": true}))[0]
        self.assertEqual((pdfwords.letters(page.text), page.coded), ("bbb", 2))

    def test_an_odd_space_printed_often_counts_once(self):
        font = embedded_font((SQUARE, b"", SQUARE, SQUARE), "ABCDEF+Calibri", {1: " ", 2: "\u202f", 3: "a"})
        page = pdfwords.read_document(pdf([[coded(50, 150, (3, 1, 3, 2, 3, 2, 3, 2, 3))]], fonts={"F2": font}))[0]
        self.assertEqual((pdfwords.letters(page.text), page.coded), ("aaaaa", 0))

    def test_ordinary_pages_are_read_as_before(self):
        raw = pdf([[(50, 100, LINE), (50, 112, "Tweede regel van de bladzijde.")], [(50, 100, "tweede bladzijde")]])
        old = [pdfwords.letters(text) for text in self._old_reading(raw)]
        self.assertEqual(page_letters(raw), old)
        self.assertEqual([page.left_out for page in pdfwords.read_document(raw)], [{}, {}])
        self.assertEqual(pdfwords.read_pages(raw), [page.text for page in pdfwords.read_document(raw)])

    @staticmethod
    def _old_reading(raw):
        import pypdfium2

        document = pypdfium2.PdfDocument(raw)
        try:
            return [document[i].get_textpage().get_text_bounded() for i in range(len(document))]
        finally:
            document.close()


class LineEndTests(SimpleTestCase):
    def test_the_hyphen_mark_at_a_line_end_ends_the_line(self):
        raw = pdf([[(50, 100, "Reclamer a nouveau des moyens supplemen-"), (50, 140, "Nr. 7 van de heren Vermeersch en Van Lommel")]])
        text = pdfwords.read_pages(raw)[0]
        self.assertNotIn("\x02", text)
        self.assertIn("Nr. 7 van de heren Vermeersch en Van Lommel", pdfwords.lines(text))
        self.assertEqual(sheets.heading_numbers(pdfwords.read_pages(raw)), {"nl": [7], "fr": []})

    def test_the_heading_counter_ends_a_line_at_the_mark_in_any_text(self):
        found = sheets.heading_numbers(["dans notre pays. Réclamer à nouveau des moyens supplémen\x02Nr. 7 van de heren Vermeersch c.s.\r\nN° 7 de MM. Vermeersch et consorts"])
        self.assertEqual(found, {"nl": [7], "fr": [7]})
        self.assertEqual(sheets.COUNTER, "heading-count-0.3")


class LayerTests(SimpleTestCase):
    def test_different_letters_drawn_on_one_spot_mark_it(self):
        page = pdfwords.read_document(pdf([[(50, 100, LINE), (300, 300, "Dossier van de commissie"), (300, 300, "1234567890 1234567890 12")]]))[0]
        self.assertTrue(page.spots)
        for x0, top, x1, bottom in page.spots:  # top-down, as stored blocks give boxes
            self.assertTrue(295 < x0 and x1 < 460 and 285 < top and bottom < 305, page.spots)
        self.assertEqual(pdfwords.read_document(pdf([[(50, 100, LINE), (50, 112, "Ffi fl ij AV Wa To")]]))[0].spots, ())

    def test_a_page_number_drawn_half_over_the_footer_marks_a_spot(self):
        # 56K0659001 p. 32: "10" drawn after the footer's second line, a little below the end of its first ("VAN DE");
        # no centre lies in the other's box, the boxes overlap
        width = pdfwords.read_document(pdf([[(300, 300, "Bescherming van de"), (300, 314, "minderheidsaandeelhouders")]]))[0]
        page = pdfwords.read_document(pdf([[(50, 100, LINE), (300, 300, "Bescherming van de"), (300, 314, "minderheidsaandeelhouders"), (378, 305.5, "10")]]))[0]
        self.assertTrue(page.spots, page.spots)
        self.assertEqual(width.spots, ())

    def test_a_spot_on_a_turned_page_or_a_moved_media_box_lies_where_the_stored_block_lies(self):
        # The stored blocks give a turned page as pdfplumber turns it, and a MediaBox that does not start at 0 0 as
        # pdfplumber places it: the spot must meet the stored block of its line and of no other line. The letters are
        # drawn turned with the page, so that they read across it as it is shown.
        def upright(x, y, text, rotate):
            cos, sin = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rotate]
            return b"BT /F1 10 Tf %d %d %d %d %d %d Tm (%s) Tj ET\n" % (cos, sin, -sin, cos, x, y, text.encode())
        for mediabox in ((0, 0, 595, 842), (10, 20, 605, 862), (-30, -40, 565, 802)):
            for rotate in (0, 90, 180, 270):
                with self.subTest(mediabox=mediabox, rotate=rotate):
                    raw = pdf([[upright(150, 600, "Dit is een gewone regel", rotate), upright(350, 300, "Dossier van de commissie", rotate),
                                upright(350, 300, "1234567890 1234567890 12", rotate)]], rotate=rotate, mediabox=mediabox)
                    page = pdfwords.read_document(raw)[0]
                    _, blocks = extract_blocks(raw)
                    layer = [b for b in blocks if "1" in b.text and b.role == "body"]
                    plain = [b for b in blocks if "1" not in b.text and b.role == "body"]
                    self.assertEqual((len(layer), len(plain)), (1, 1), [b.text for b in blocks])
                    box = lambda b: (b.x0, b.top, b.x1, b.bottom)
                    count = pdfwords.compare_page([layer[0].text, " ".join(reversed(plain[0].text.split(" ")))], page, boxes=[box(layer[0]), box(plain[0])])
                    self.assertEqual((count.layered, count.apart), (1, 1), (page.spots, box(layer[0]), box(plain[0])))

    def test_overlapping_letters_that_do_not_read_across_the_stored_page_mark_no_spot(self):
        # Text set sideways (or a page turned while its text is not): the stored lines of a block lie side by side, so a
        # share of the block's height is no line. Such letters drawn over each other are counted, and mark no spot: the
        # lines there count apart, towards a disagreement.
        def side(x, text):
            return b"BT /F1 10 Tf 0 1 -1 0 %d 300 Tm (%s) Tj ET\n" % (x, text.encode())
        items = [(50, 100, LINE)] + [side(300 + 12 * n, f"Regel {n} van de tabel die zijwaarts staat") for n in range(6)]
        raw = pdf([items + [side(372, "Dossier van de commissie"), side(372, "1234567890 1234567890 12")]])
        page = pdfwords.read_document(raw)[0]
        self.assertEqual((page.spots, page.sideways_spots > 0), ((), True))
        block = [b for b in extract_blocks(raw)[1] if "Regel" in b.text][0]
        lines = block.text.split("\n")
        self.assertEqual(len(lines), 7)
        lines[5] = " ".join(reversed(lines[5].split(" ")))
        count = pdfwords.compare_page(lines, page, boxes=text_rules.line_boxes((block.x0, block.top, block.x1, block.bottom), len(lines)))
        self.assertEqual((count.layered, count.apart), (0, 2))

    def test_a_kerned_pair_is_no_layer(self):
        # italic "ij" set tight: the j reaches over the i before it (56K1923003 p. 9, 56K1550006 p. 10)
        page = pdfwords.read_document(pdf([[(50, 100, LINE), b"BT /F1 10 Tf 1 0 0 1 50 300 Tm [(de bi) 150 (j zijn) 150 (j) ] TJ ET\n"]]))[0]
        self.assertEqual((pdfwords.letters(page.text)[-10:], page.spots), ("debijzijnj", ()))
        # and over the l across the narrow i, two glyphs back (italic "duidelijk", 56K1921001 p. 267, 56K1244001 p. 253)
        page = pdfwords.read_document(pdf([[(50, 100, LINE), b"BT /F1 10 Tf 1 0 0 1 50 300 Tm [(duideli) 300 (jk) ] TJ ET\n"]]))[0]
        self.assertEqual((pdfwords.letters(page.text)[-9:], page.spots), ("duidelijk", ()))


class TableCellTests(SimpleTestCase):
    """pdf:T1 by the plan's definition: the first way reads a table row by row with a tab between the cells; the check
    looks each cell up as its own run, since PDFium gives the cells in the file's order."""

    def test_each_cell_of_a_row_is_looked_up_as_its_own_run(self):
        row = "Kredieten voor vastleggingen\tKredieten voor vereffeningen"
        page = pdfwords.compare_page([row], "Kredieten voor vereffeningen\r\nKredieten voor vastleggingen")
        self.assertEqual((page.lines, page.apart, page.only_stored, page.only_second), (2, 0, 0, 0))
        joined = pdfwords.compare_page([row.replace("\t", " ")], "Kredieten voor vereffeningen\r\nKredieten voor vastleggingen")
        self.assertEqual((joined.lines, joined.apart), (1, 1))

    def test_a_cell_that_does_not_stand_as_a_run_is_apart_and_short_cells_count_on_their_letters(self):
        page = pdfwords.compare_page(["01 01\t11.00.01\tBegrotingspost een"], "01 01 11.00.01 Begrotings een post")
        self.assertEqual((page.lines, page.apart, page.only_stored, page.only_second), (1, 1, 0, 0))


class NotTextAreaTests(SimpleTestCase):
    def test_the_letters_in_a_not_text_area_are_left_out_and_those_pdfium_can_read_are_counted(self):
        raw = pdf([[(50, 100, LINE), coded(50, 400), (50, 420, "Leesbaar in het vak")]], fonts={"F2": CODED_FONT})
        page = pdfwords.read_document(raw, not_text={1: [(40, 385, 400, 430)]})[0]
        self.assertEqual(pdfwords.letters(page.text), pdfwords.letters(LINE))
        self.assertEqual((page.coded, page.in_not_text, page.readable_in_not_text), (0, 5 + ink("Leesbaar in het vak"), ink("Leesbaar in het vak")))

    def test_a_not_text_area_on_a_turned_page_or_a_moved_media_box_is_placed_as_the_stored_blocks(self):
        # The area is given as stored blocks give boxes: on a turned page, turned as pdfplumber turns it.
        for mediabox in ((0, 0, 595, 842), (10, 20, 605, 862)):
            for rotate in (0, 90, 180, 270):
                with self.subTest(mediabox=mediabox, rotate=rotate):
                    raw = pdf([[(50, 100, LINE), coded(50, 400)]], fonts={"F2": CODED_FONT}, rotate=rotate, mediabox=mediabox)
                    _, blocks = extract_blocks(raw)
                    area = unread_areas(blocks)
                    self.assertEqual(len(area), 1, [b.text for b in blocks])
                    page = pdfwords.read_document(raw, not_text={1: area})[0]
                    self.assertEqual((page.in_not_text, page.coded, pdfwords.letters(page.text)), (5, 0, pdfwords.letters(LINE)))

    def test_a_not_text_area_of_text_set_sideways_is_placed_as_the_stored_blocks(self):
        raw = pdf([[(50, 100, LINE), b"BT /F2 10 Tf 0 1 -1 0 300 300 Tm <005A002F0004017D018C> Tj ET\n"]], fonts={"F2": CODED_FONT})
        area = unread_areas(extract_blocks(raw)[1])
        self.assertEqual(len(area), 1)
        page = pdfwords.read_document(raw, not_text={1: area})[0]
        self.assertEqual((page.in_not_text, page.coded, pdfwords.letters(page.text)), (5, 0, pdfwords.letters(LINE)))

    def test_letters_a_clip_cuts_off_on_a_turned_page_are_left_out(self):
        clip = b"q 50 700 200 50 re W n BT /F1 10 Tf 1 0 0 1 60 720 Tm (Binnen de pagina) Tj ET BT /F1 10 Tf 1 0 0 1 300 720 Tm (Buiten de pagina) Tj ET Q\n"
        for rotate in (90, 180, 270):
            with self.subTest(rotate=rotate):
                page = pdfwords.read_document(pdf([[clip]], rotate=rotate))[0]
                self.assertEqual((pdfwords.letters(page.text), page.left_out), ("binnendepagina", {"not-painted": ink("Buiten de pagina")}))


class ReadableInAreaTests(SimpleTestCase):
    def test_a_readable_letter_of_an_area_is_matched_only_with_a_stored_letter_at_its_place(self):
        line = "Deze wet regelt een aangelegenheid"
        reading = pdfwords.PageReading(line, readable=(("x", (300.0, 500.0, 306.0, 510.0)),))

        def count(blocks):
            page = pdfwords.compare_page([line], reading, characters_only=["x"], blocks=blocks)
            return page.only_stored, page.only_second, page.readable_unstored
        # a stored letter PDFium does not give and a dropped letter of an area are two errors, wherever one of them is
        self.assertEqual(count(()), (1, 0, 1))
        self.assertEqual(count([("x", (50.0, 20.0, 60.0, 30.0))]), (1, 0, 1))
        self.assertEqual(count([("y", (298.0, 498.0, 310.0, 512.0)), ("x", (50.0, 20.0, 60.0, 30.0))]), (1, 0, 1))
        self.assertEqual(count([("x", (298.0, 498.0, 310.0, 512.0))]), (0, 0, 0))

    def test_one_stored_letter_answers_for_one_letter_of_an_area(self):
        at = (300.0, 500.0, 306.0, 510.0)
        page = pdfwords.compare_page([], pdfwords.PageReading("", readable=(("x", at), ("x", at))), characters_only=["x"], blocks=[("x", at)])
        self.assertEqual((page.only_stored, page.readable_unstored), (0, 1))


class Stored(TestCase):
    """A document whose text the first way stores from a built PDF; the pdf-text rules are run on it directly."""

    def store(self, pages, fonts=None, edit=None):
        raw = pdf(pages, fonts=fonts)
        digest = archive.sha256_hex(raw)
        snap = SourceSnapshot.objects.create(url="https://www.dekamer.be/FLWB/PDF/56/0007/56K0007001.pdf", kind="pdf", sha256=digest, content_sha256=digest,
                                             retrieved_at=datetime(2026, 1, 1, tzinfo=timezone.utc), byte_length=len(raw), origin="offline")
        dossier = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="7", title="Wetsontwerp")
        doc = Document.objects.create(dossier=dossier, code_raw="56K0007001", body="K", number="001", snapshot=snap)
        text = store_text(doc, snap, extract_blocks(raw))
        if edit:
            edit(text)
        self.raw = raw
        return DocumentText.objects.get(pk=text.pk)

    def verdict(self, text):
        with mock.patch.object(outcome, "load_copy", return_value=self.raw):
            return text_rules.verdict(text)


BODY = [(50, 100 + 13 * n, f"Regel {n} van de memorie van toelichting bij dit wetsontwerp") for n in range(40)]
COVER = [[(50, 100, "KAMER VAN VOLKSVERTEGENWOORDIGERS")], [(50, 100, "Afkortingen bij de nummering van de publicaties")]]


class TextRuleTests(Stored):
    def test_versions(self):
        self.assertEqual((pdfwords.READER, text_rules.RULES, text_rules.TEXT_CHARACTERS, text_rules.TEXT_LINES), ("pdfium-text-0.3-dev3", "text-rules-0.4-dev2", 0, 0))
        self.assertIn("coded-font", text_rules.REASONS)
        self.assertIn("overlapping-layers", text_rules.REASONS)

    def test_one_line_of_a_long_document_that_does_not_stand_as_one_run_disagrees(self):
        def swap(text):  # the words of one stored line put in another order: the same letters, another line
            block = TextBlock.objects.filter(doc_text=text, page=3, role="body").first()
            lines = block.text.split("\n")
            lines[0] = " ".join(reversed(lines[0].split(" ")))
            block.text = "\n".join(lines)
            block.save()
        out = self.verdict(self.store(COVER + [BODY] * 3, edit=swap))
        self.assertEqual((out.verdict, out.detail["lines_apart"], out.detail["only_stored"], out.detail["only_second"]), (DISAGREE, 1, 0, 0))

    def test_a_coded_annex_marked_not_text_is_left_out_of_both_counts(self):
        pages = COVER + [BODY, [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n) for n in range(20)]]
        text = self.store(pages, fonts={"F2": CODED_FONT})
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="not-text").exists())
        out = self.verdict(text)
        self.assertEqual(out.verdict, AGREE, out.summary)
        self.assertEqual((out.detail["pages_coded"], out.detail["coded_second"] + out.detail["in_not_text"] > 0, out.detail["readable_in_not_text"]), (1, True, 0))
        self.assertEqual(out.detail["coded_page_numbers"], [4])
        self.assertIn("On 1 page(s) (page 4) text is in a font that gives no letters", out.summary)
        stored, second = (m["answer"]["characters"] for m in out.methods)  # the reason of an area is no stored text
        self.assertEqual(stored, second)

    def test_many_coded_pages_are_all_listed_and_the_first_twenty_named(self):
        pages = COVER + [[(50, 100, LINE), coded(50, 200)] for _ in range(22)]
        out = self.verdict(self.store(pages, fonts={"F2": CODED_FONT}))
        self.assertEqual((out.detail["pages_coded"], out.detail["coded_page_numbers"]), (22, list(range(3, 25))), out.summary)
        self.assertIn(f"On 22 page(s) (pages {', '.join(map(str, range(3, 23)))} and 2 more) text is in a font", out.summary)

    def test_font_codes_still_stored_are_left_out_of_both_counts(self):
        def as_before_pdf6(text):  # what readers before pdftext-0.8 stored: the codes, as the text of body blocks
            areas = TextBlock.objects.filter(doc_text=text, role="not-text")
            self.assertTrue(areas.exists())
            areas.update(role="body", text="(cid:90)(cid:47)(cid:4)(cid:381)(cid:396)")
        pages = COVER + [BODY, [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n) for n in range(20)]]
        out = self.verdict(self.store(pages, fonts={"F2": CODED_FONT}, edit=as_before_pdf6))
        self.assertEqual((out.verdict, out.detail["only_stored"], out.detail["only_second"], out.detail["lines_coded"] > 0, out.detail["not_text_blocks"]),
                         (AGREE, 0, 0, True, 0), out.summary)

    def test_a_line_with_letters_missing_is_counted_and_reads_the_same_in_both(self):
        mixed = b"BT /F1 10 Tf 1 0 0 1 50 200 Tm (Een regel met een gat ) Tj /F2 10 Tf <005A002F0004> Tj /F1 10 Tf ( en het einde ervan) Tj ET\n"
        text = self.store(COVER + [BODY[:10] + [mixed]], fonts={"F2": CODED_FONT})
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="body", text__contains="\ufffd").exists())
        out = self.verdict(text)
        self.assertEqual((out.verdict, out.detail["lines_coded"], out.detail["only_stored"], out.detail["only_second"]), (AGREE, 1, 0, 0), out.summary)
        self.assertIn("1 stored line(s) with letters missing", out.summary)

    def test_a_footer_without_letters_is_left_out_and_counted_apart_whatever_its_language(self):
        text = self.store(COVER + [BODY[:10] + [coded(50, 30)]], fonts={"F2": CODED_FONT})
        self.assertEqual(list(TextBlock.objects.filter(doc_text=text, role="not-text").values_list("margin", flat=True)), [True])
        out = self.verdict(text)
        self.assertEqual((out.verdict, out.detail["not_text_blocks"], out.detail["not_text_margin"], out.detail["readable_in_not_text"]), (AGREE, 1, 1, 0), out.summary)
        self.assertIn("1 of them in a page header or footer", out.summary)
        TextBlock.objects.filter(doc_text=text, role="not-text").update(language="nl")
        self.assertEqual(self.verdict(text).detail, out.detail)

    def test_a_letter_that_only_overlaps_a_glyph_without_letters_is_not_in_its_area(self):
        # 56K1368001 p. 139: the "3" of the footer's "3e" stands over the box of the raised Calibri "e": its centre lies
        # in the area, most of it need not; the first way stores it as text of the footer
        footer = [b"BT /F1 10 Tf 1 0 0 1 50 812 Tm (3) Tj ET\n", coded(52, 30, (1059,))]
        text = self.store(COVER + [BODY[:10] + footer], fonts={"F2": CODED_FONT})
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="running", text__startswith="3").exists())
        out = self.verdict(text)
        self.assertEqual((out.verdict, out.detail["only_stored"], out.detail["readable_in_not_text"], out.detail["not_text_margin"]), (AGREE, 0, 0, 1), out.summary)

    def test_a_glyph_number_on_a_right_to_left_letter_in_an_unread_area_is_no_readable_letter(self):
        annex = [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n, (1658, 1059, 1, 381)) for n in range(5)]
        out = self.verdict(self.store(COVER + [BODY, annex], fonts={"F2": CODED_FONT}))
        self.assertEqual((out.verdict, out.detail["readable_in_not_text"]), (AGREE, 0), out.summary)

    def test_a_document_wholly_in_a_font_that_gives_no_letters_is_not_comparable(self):
        out = self.verdict(self.store([[coded(50, 100 + 13 * n) for n in range(20)] for _ in range(3)], fonts={"F2": CODED_FONT}))
        self.assertEqual((out.verdict, out.detail["reason_class"]), (UNANSWERED, "coded-font"))

    def test_two_layers_of_text_and_nothing_else_are_not_comparable(self):
        layered = BODY[:10] + [(300, 400, "Dossier van de commissie"), (300, 400, "1234567890 1234567890 12")]
        out = self.verdict(self.store(COVER + [layered]))
        self.assertEqual((out.verdict, out.detail["reason_class"], out.detail["lines_layered"], out.detail["lines_apart"]), (UNANSWERED, "overlapping-layers", 1, 0), out.summary)

    def test_a_spot_counts_only_for_the_line_of_the_block_it_lies_on(self):
        # The layer is the last line of a block of eleven; the first line of the same block, far above it, has its
        # words in another order: that line is apart, not layered, and the row disagrees.
        layered = BODY[:10] + [(50, 230, "Dossier van de commissie"), (50, 230, "1234567890 1234567890 12")]

        def swap(text):
            block = TextBlock.objects.get(doc_text=text, page=3, role="body")
            lines = block.text.split("\n")
            self.assertEqual(len(lines), 11)
            lines[0] = " ".join(reversed(lines[0].split(" ")))
            block.text = "\n".join(lines)
            block.save()
        out = self.verdict(self.store(COVER + [layered], edit=swap))
        self.assertEqual((out.verdict, out.detail["lines_apart"], out.detail["lines_layered"]), (DISAGREE, 1, 1), out.summary)

    def test_letters_the_second_reader_reads_in_a_not_text_area_make_the_row_disagree(self):
        # An area marked as not text where PDFium reads letters with a Unicode value: the first way may have dropped
        # readable text, so the row does not agree.
        pages = COVER + [BODY, [(50, 80, "Bijlage: impactanalyse"), (50, 300, "Leesbaar in het vak dat geen tekst zou zijn")]]

        def not_text(text):
            block = TextBlock.objects.get(doc_text=text, text__contains="Leesbaar")
            block.role, block.text = "not-text", "the font of this passage gives no letters (font Helvetica)"
            block.save()
        out = self.verdict(self.store(pages, edit=not_text))
        readable = len(pdfwords.letters("Leesbaar in het vak dat geen tekst zou zijn"))
        self.assertEqual((out.verdict, out.detail["readable_in_not_text"]), (DISAGREE, readable), out.summary)
        self.assertIn("marks as not text", out.summary)
        # the page is named among those that differ, with its count
        self.assertEqual((out.detail["pages_differing"], [(p["page"], p["readable_unstored"]) for p in out.detail["worst_pages"]]), (1, [(4, readable)]))
        self.assertIn("1 of 4 page(s) differ", out.summary)
        with mock.patch.object(outcome, "load_copy", return_value=self.raw):
            call_command("cross_check", "56", "--dossier", "56K0007", "--check", "pdf-text", stdout=StringIO())
        self.assertContains(self.client.get("/checks/56/?check=pdf-text&verdict=disagree"), f"page 4 (0 + 0 characters, 0 of 1 lines, {readable} letter(s) read in an area marked as not text)")

    def test_hidden_text_is_left_out_on_both_sides_and_the_row_agrees(self):
        hidden = BODY + [b"q 40 300 500 200 re W n\n", (50, 700, "Nr. 8 van de heer Van Quickenborne"), b"Q\n"]
        out = self.verdict(self.store(COVER + [hidden]))
        self.assertEqual((out.verdict, out.detail["left_out"]), (AGREE, {"not-painted": ink("Nr. 8 van de heer Van Quickenborne")}), out.summary)


class NotTextFromTheFirstWayTests(Stored):
    """The blocks of kind "not-text" as the first way stores them (fix item PDF-6), end to end."""

    def test_the_first_way_marks_a_coded_passage_and_the_check_leaves_its_area_out(self):
        text = self.store(COVER + [BODY, [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n) for n in range(20)]], fonts={"F2": CODED_FONT})
        self.assertFalse(TextBlock.objects.filter(doc_text=text, text__contains="(cid:").exists())
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="not-text").exists())
        out = self.verdict(text)
        self.assertEqual((out.verdict, out.detail["pages_coded"], out.detail["lines_coded"]), (AGREE, 1, 0), out.summary)
