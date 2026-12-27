"""PDF-7: the check's own reading of a PDF (PDFium). What it leaves out as not painted, copies drawn on one spot, glyphs
without a Unicode value, the hyphen mark at a line end, different letters drawn on one spot, and the pdf-text rules that
leave coded passages and overlapping layers apart with no share tolerance.

Every file is built here (tests/pdf_builder.py); nothing is fetched and no official PDF is used.
"""
from datetime import datetime, timezone
from unittest import mock, skipUnless

from django.test import SimpleTestCase, TestCase, tag

from crosscheck import outcome, pdfwords, sheets
from crosscheck.models import AGREE, DISAGREE, UNANSWERED
from crosscheck.rules import text as text_rules
from legislation.handlers import store_text
from legislation.models import DocumentText, TextBlock
from legislation.pdftext import extract_blocks
from sources import archive
from sources.models import Document, Dossier, SourceSnapshot

from .pdf_builder import CODED_FONT, pdf

LINE = "Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet."


def ink(text: str) -> int:
    """The characters of a text that are not spaces: those the painted rules judge and count."""
    return len(text.replace(" ", ""))


def page_letters(raw: bytes, **kw) -> list[str]:
    return [pdfwords.letters(page.text) for page in pdfwords.read_document(raw, **kw)]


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
        self.assertEqual(sheets.COUNTER, "heading-count-0.2")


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
                    area = [(b.x0, b.top, b.x1, b.bottom) for b in blocks if pdfwords.CODED in b.text]
                    self.assertEqual(len(area), 1, [b.text for b in blocks])
                    page = pdfwords.read_document(raw, not_text={1: area})[0]
                    self.assertEqual((page.in_not_text, page.coded, pdfwords.letters(page.text)), (5, 0, pdfwords.letters(LINE)))

    def test_a_not_text_area_of_text_set_sideways_is_placed_as_the_stored_blocks(self):
        raw = pdf([[(50, 100, LINE), b"BT /F2 10 Tf 0 1 -1 0 300 300 Tm <005A002F0004017D018C> Tj ET\n"]], fonts={"F2": CODED_FONT})
        area = [(b.x0, b.top, b.x1, b.bottom) for b in extract_blocks(raw)[1] if pdfwords.CODED in b.text]
        self.assertEqual(len(area), 1)
        page = pdfwords.read_document(raw, not_text={1: area})[0]
        self.assertEqual((page.in_not_text, page.coded, pdfwords.letters(page.text)), (5, 0, pdfwords.letters(LINE)))

    def test_letters_a_clip_cuts_off_on_a_turned_page_are_left_out(self):
        clip = b"q 50 700 200 50 re W n BT /F1 10 Tf 1 0 0 1 60 720 Tm (Binnen de pagina) Tj ET BT /F1 10 Tf 1 0 0 1 300 720 Tm (Buiten de pagina) Tj ET Q\n"
        for rotate in (90, 180, 270):
            with self.subTest(rotate=rotate):
                page = pdfwords.read_document(pdf([[clip]], rotate=rotate))[0]
                self.assertEqual((pdfwords.letters(page.text), page.left_out), ("binnendepagina", {"not-painted": ink("Buiten de pagina")}))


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
        self.assertEqual((pdfwords.READER, text_rules.RULES, text_rules.TEXT_CHARACTERS, text_rules.TEXT_LINES), ("pdfium-text-0.2", "text-rules-0.2", 0, 0))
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

        def not_text(text):  # what PDF-6 stores: the coded passage as one block of kind not-text, with its area
            coded_blocks = TextBlock.objects.filter(doc_text=text, text__contains="(cid:")
            self.assertTrue(coded_blocks.exists())  # the first way before PDF-6
            box = [min(b.x0 for b in coded_blocks), min(b.top for b in coded_blocks), max(b.x1 for b in coded_blocks), max(b.bottom for b in coded_blocks)]
            coded_blocks.update(role="not-text", text="the font of this passage gives no letters (font JTEJOL+Calibri)", x0=box[0], top=box[1], x1=box[2], bottom=box[3])
        out = self.verdict(self.store(pages, fonts={"F2": CODED_FONT}, edit=not_text))
        self.assertEqual(out.verdict, AGREE, out.summary)
        self.assertEqual((out.detail["pages_coded"], out.detail["coded_second"] + out.detail["in_not_text"] > 0, out.detail["readable_in_not_text"]), (1, True, 0))
        self.assertIn("a font that gives no letters", out.summary)

    def test_font_codes_still_stored_are_left_out_of_both_counts(self):
        pages = COVER + [BODY, [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n) for n in range(20)]]
        out = self.verdict(self.store(pages, fonts={"F2": CODED_FONT}))
        self.assertEqual((out.verdict, out.detail["only_stored"], out.detail["only_second"], out.detail["lines_coded"] > 0), (AGREE, 0, 0, True), out.summary)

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
        self.assertEqual((out.verdict, out.detail["readable_in_not_text"]), (DISAGREE, len(pdfwords.letters("Leesbaar in het vak dat geen tekst zou zijn"))), out.summary)
        self.assertIn("marks as not text", out.summary)

    def test_hidden_text_is_left_out_on_both_sides_and_the_row_agrees(self):
        hidden = BODY + [b"q 40 300 500 200 re W n\n", (50, 700, "Nr. 8 van de heer Van Quickenborne"), b"Q\n"]
        out = self.verdict(self.store(COVER + [hidden]))
        self.assertEqual((out.verdict, out.detail["left_out"]), (AGREE, {"not-painted": ink("Nr. 8 van de heer Van Quickenborne")}), out.summary)


@tag("waits-for-pdf6")
@skipUnless("not-text" in dict(TextBlock._meta.get_field("role").choices), "waits for PDF-6: the first way does not yet store blocks of kind not-text")
class NotTextFromTheFirstWayTests(Stored):
    """Runs by itself once PDF-6 adds the role "not-text" to the stored blocks."""

    def test_the_first_way_marks_a_coded_passage_and_the_check_leaves_its_area_out(self):
        text = self.store(COVER + [BODY, [(50, 80, "Bijlage: impactanalyse")] + [coded(50, 120 + 13 * n) for n in range(20)]], fonts={"F2": CODED_FONT})
        self.assertFalse(TextBlock.objects.filter(doc_text=text, text__contains="(cid:").exists())
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="not-text").exists())
        out = self.verdict(text)
        self.assertEqual((out.verdict, out.detail["pages_coded"], out.detail["lines_coded"]), (AGREE, 1, 0), out.summary)
