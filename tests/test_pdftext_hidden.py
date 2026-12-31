"""PDF-11 (pdftext-0.10, pdfium-text-0.3): a letter is stored when a reader of the printed page sees it. Each page is read by
the stored text's reader and by the check's, which decide by different means: from the colours and shapes, in the order
they are painted, and from what changes in the picture of the page when the letters are hidden."""
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import pdfwords
from legislation.pdfpaint import no_ink

from .pdf_builder import Font, pdf
from .test_pdftext_painted import painted_text

LINE = (50, 100, "Een gewone regel van de tekst")
UNDER = (50, 200, "Bedekte woorden")
BOX = b"45 632 200 20 re f\n"  # over the line at 200
STATES = ("/ExtGState << /Soft << /SMask << /S /Alpha /G 99 0 R >> >> /NoMask << /SMask /None >> /Normal << /BM /Normal >> /Over << /op true >> /None << /ca 0 /CA 0 >> /Half << /ca .5 >> /Full << /ca 1 /BM /Normal >> /Multiply << /BM /Multiply >> >> "
          "/ColorSpace << /Spot [/Separation /Blauw /DeviceCMYK << /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 .5 0 0] /N 1 >>] "
          "/Odd [/Separation /Rood /DeviceCMYK << /FunctionType 2 /Domain [0 1] /C0 [0 1 1 0] /C1 [1 0 0 0] /N 1 >>] >>")


def letters(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


def image(x, y, width, height, grey=0x80):
    return b"q %d 0 0 %d %d %d cm BI /W 1 /H 1 /CS /G /BPC 8 ID %c EI Q\n" % (width, height, x, y, grey)


class HiddenTests(SimpleTestCase):
    def check(self, items, *seen, instead=(), **options):
        raw = pdf([[LINE, *items]], entries=STATES, **options)
        for old, new in instead:
            self.assertIn(old, raw)
            raw = raw.replace(old, new)
        want = sorted(letters("".join((LINE[2], *seen))))
        stored, dropped = painted_text(raw)
        page = pdfwords.read_document(raw)[0]
        self.assertEqual(sorted(letters(stored)), want, "stored")
        self.assertEqual(sorted(letters(page.text)), want, "PDFium")
        return dropped, page.left_out

    def test_a_line_under_a_white_box_painted_later_is_not_stored(self):
        """56K1650005 p.1 holds the footer of another session under a white box, and the new one on top of it."""
        dropped, left_out = self.check([UNDER, b"1 g " + BOX + b"0 g\n"])
        self.assertEqual((dropped["covered"], left_out["not-painted"]), (14, 14))

    def test_the_same_line_drawn_again_on_the_box_is_stored_once(self):
        self.check([UNDER, b"1 g " + BOX + b"0 g\n", UNDER], UNDER[2])

    def test_another_line_on_the_box_is_stored_and_the_one_under_it_is_not(self):
        """PDFium gives the letters that both lines have at one place of one of the two lines only."""
        self.check([(50, 200, "2025 2026"), b"1 g " + BOX + b"0 g\n", (50, 200, "2026 2027")], "2026 2027")

    def test_a_box_painted_before_the_line_does_not_hide_it(self):
        self.check([b".9 g " + BOX + b"0 g\n", UNDER], UNDER[2])

    def test_a_box_that_lets_through_does_not_hide_a_line(self):
        for state in (b"/Half", b"/None", b"/Multiply"):
            with self.subTest(state=state):
                self.check([UNDER, b"q " + state + b" gs .9 g " + BOX + b"Q\n"], UNDER[2])
        self.check([UNDER, b"q /Full gs .9 g " + BOX + b"Q\n"])

    def test_a_box_over_half_of_a_line_hides_that_half(self):
        self.check([(50, 200, "Links rechts"), b"1 g 45 632 30 20 re f 0 g\n"], "rechts")

    def test_an_image_hides_no_letter_since_it_may_show_it(self):
        """56K1231001 p.7: the middle of "Rechtvaardige" is drawn again as an image over the letters."""
        self.check([UNDER, image(45, 632, 200, 20)], UNDER[2])
        self.check([UNDER, image(45, 632, 30, 20)], UNDER[2])
        self.check([UNDER, b"1 g " + BOX + b"0 g\n", image(45, 632, 200, 20)])
        self.check([image(45, 632, 200, 20, 0x20), b"1 g BT /F1 10 Tf 1 0 0 1 50 642 Tm (Wit op beeld) Tj ET 0 g\n"], "Wit op beeld")

    def test_the_outline_of_a_box_does_not_hide_a_line(self):
        self.check([UNDER, b"0 G .5 w 45 632 200 20 re S\n"], UNDER[2])

    def test_letters_in_the_colour_of_their_ground_are_not_stored(self):
        """56K1336001 p.71: white words left on the white page; here also blue on the same blue."""
        ink = b"0 0 .6 rg "
        self.check([ink + BOX + ink + b"BT /F1 10 Tf 1 0 0 1 50 642 Tm (Blauw op blauw) Tj ET 0 g\n"])
        self.check([ink + BOX + b"1 1 0 rg BT /F1 10 Tf 1 0 0 1 50 642 Tm (Geel op blauw) Tj ET 0 g\n"], "Geel op blauw")

    def test_a_rule_of_the_same_colour_behind_letters_does_not_hide_them(self):
        """56K1286001 p.35: white figures on a blue chart whose white grid line runs behind them."""
        self.check([b"0 0 .6 rg " + BOX + b"1 g 45 645 200 1 re f BT /F1 10 Tf 1 0 0 1 50 642 Tm (Wit op blauw) Tj ET 0 g\n"], "Wit op blauw")

    def test_a_separation_without_ink_is_white_and_with_ink_is_not(self):
        spot = b"/Spot cs %s scn BT /F1 10 Tf 1 0 0 1 50 642 Tm (Steunkleur) Tj ET 0 g\n"
        self.check([spot % b"0"])
        self.check([spot % b"1"], "Steunkleur")

    def test_letters_without_opacity_are_not_stored(self):
        line = b"q %s gs BT /F1 10 Tf 1 0 0 1 50 642 Tm (Doorzichtig) Tj ET Q\n"
        self.check([line % b"/None"])
        self.check([line % b"/Half"], "Doorzichtig")

    def test_a_form_drawn_without_opacity_shows_no_letters(self):
        form = {"Fm": ((0, 0, 595, 842), b"BT /F1 10 Tf 1 0 0 1 50 642 Tm (In een vorm) Tj ET")}
        self.check([b"q /None gs /Fm Do Q\n"], forms=form)
        self.check([b"q /Fm Do Q\n"], "In een vorm", forms=form)

    def test_a_title_drawn_in_clipped_slices_is_stored_once(self):
        """56K1225001 p.29: a title with a colour gradient is drawn once for each strip of it."""
        slices = [b"q %d 632 6 20 re W n %.2f 0 0 rg BT /F1 10 Tf 1 0 0 1 50 642 Tm (Verloop) Tj ET Q\n" % (48 + 6 * n, n / 10) for n in range(8)]
        self.check(slices, "Verloop")

    def test_type_too_small_to_read_is_not_stored_and_a_full_stop_is(self):
        """PDF-12: 56K0597001 p.37 holds a digit nobody can read. The type size counts, not the ink."""
        dropped, left_out = self.check([b"BT /F1 .5 Tf 1 0 0 1 50 642 Tm (Onleesbaar) Tj ET\n"])
        self.assertEqual((dropped["tiny"], left_out["tiny"]), (10, 10))
        self.check([b"BT /F1 10 Tf .05 0 0 .05 50 642 Tm (Onleesbaar) Tj ET\n"])
        self.check([b"q .05 0 0 .05 50 642 cm BT /F1 10 Tf (Onleesbaar) Tj ET Q\n"])
        self.check([b"BT /F1 .1 Tf 100 0 0 100 50 642 Tm (Leesbaar) Tj ET\n"], "Leesbaar")
        for box in ("0 0 0 0", "0 0 20 80"):  # a Type 3 font whose glyphs are drawn in points: 8 points high in type of 0.1
            glyph = b"18 0 d0 2 0 14 80 re f"
            font = Font("<< /Type /Font /Subtype /Type3 /FontBBox [%s] /FontMatrix [1 0 0 1 0 0] /CharProcs << /a {1} >> /FirstChar 97 /LastChar 97 "
                        "/Encoding << /Type /Encoding /Differences [97 /a] >> /Widths [18] /Resources << >> >>" % box,
                        (b"<< /Length %d >>\nstream\n" % len(glyph) + glyph + b"\nendstream",))
            letters, dropped = painted_text(pdf([[b"BT /T .1 Tf 1 0 0 1 50 642 Tm (aa) Tj ET\n"]], fonts={"T": font}))
            self.assertEqual((letters, dropped.get("tiny", 0)), ("aa", 0))
        raw = pdf([[(50, 200, "1 . . . . 7")]])
        self.assertEqual(painted_text(raw)[0].count("."), 4)
        self.assertEqual(pdfwords.read_document(raw)[0].text.count("."), 4)

    def kept(self, *items, **options):
        """A line under what does not certainly cover it is stored; PDFium, which draws the page, sees it as well."""
        self.check([UNDER, *items], UNDER[2], **options)

    def stored(self, *items, entries=STATES):
        """The letters stored of a page, where PDFium may judge otherwise."""
        return painted_text(pdf([[LINE, *items]], entries=entries))[0].replace(LINE[2], "").strip()

    def test_a_cover_cut_by_a_clip_of_another_shape_hides_nothing(self):
        two = b"q 0 600 40 100 re 300 600 40 100 re W n %s 0 600 340 100 re f Q 0 g\n"
        self.kept(two % b".9 g")
        self.kept(b"q 0 600 m 300 600 l 300 610 l 10 610 l 10 700 l 0 700 l h W n .9 g 0 600 300 100 re f Q\n")
        self.check([two % b"0 g", UNDER], UNDER[2])
        self.check([UNDER, b"q 40 600 300 100 re W n 1 g 0 0 595 842 re f Q\n"])  # one box: it hides

    def test_letters_that_clip_what_is_painted_after_them_are_kept(self):
        title = b"BT /F1 10 Tf 1 0 0 1 50 300 Tm 7 Tr (Titel) Tj ET 0 0 .6 rg 0 200 500 500 re f Q\n"
        self.check([UNDER, b"q " + title], UNDER[2], "Titel")

    def test_a_form_begins_in_the_colour_of_what_draws_it(self):
        line = {"Fm": ((0, 0, 595, 842), b"BT /F1 10 Tf 1 0 0 1 50 642 Tm (Wit in een vorm) Tj ET")}
        self.check([b"0 g " + BOX + b"q 1 g /Fm Do Q\n"], "Wit in een vorm", forms=line)
        self.check([b"q 1 g /Fm Do Q\n"], forms=line)
        self.check([b"1 1 0 rg /Fm Do 0 g\n", UNDER], UNDER[2], forms={"Fm": ((0, 0, 595, 842), BOX)})

    def test_a_blend_and_a_soft_mask_end_each_by_its_own_key(self):
        self.kept(b"q /Multiply gs /NoMask gs .9 g " + BOX + b"Q\n")
        self.check([UNDER, b"q /Multiply gs /Normal gs .9 g " + BOX + b"Q\n"])
        self.assertEqual(self.stored(UNDER, b"q /Soft gs /Normal gs .9 g " + BOX + b"Q\n"), UNDER[2])
        self.assertEqual(self.stored(UNDER, b"q /Soft gs /NoMask gs .9 g " + BOX + b"Q\n"), "")

    def test_what_overprints_hides_nothing(self):
        """On paper the inks under a box without ink stay; PDFium does not overprint, so the check tells the two apart."""
        self.assertEqual(self.stored(UNDER, b"q /Over gs 0 0 0 0 k " + BOX + b"Q\n"), UNDER[2])
        self.check([UNDER, b"q /Over gs 0 0 0 1 k " + BOX + b"Q\n"])  # black hides all the same (56K1650005 p.1)

    def test_a_thick_line_hides_what_it_covers_and_no_more(self):
        red = b"q 1 0 0 RG %s S Q\n"
        self.check([(50, 200, "Links"), (120, 200, "rechts"), red % b"20 w 45 645 m 110 645 l"], "rechts")
        self.check([(50, 200, "Links"), (120, 200, "rechts"), red % b"70 w 82 632 m 82 660 l"], "rechts")
        self.check([(50, 200, "Links"), red % b"40 w 80 642 m 200 642 l"], "Links")  # not beyond its end
        self.kept(red % b"20 w [2 60] 0 d 45 642 m 300 642 l")
        self.kept(red % b"10 0 0 1 0 0 cm 2 w 0 640 m 50 640 l")
        self.kept(red % b"4 w 45 632 m 300 660 l")  # slanted

    def test_a_layer_hides_nothing(self):
        """It may be switched off; whether it is, is not looked up."""
        self.assertEqual(self.stored(UNDER, b"/OC /MC0 BDC .9 g " + BOX + b"EMC\n"), UNDER[2])
        self.assertEqual(self.stored(UNDER, b"/OC /MC0 BDC EMC .9 g " + BOX), "")

    def test_after_a_form_the_page_goes_on_where_it_was(self):
        form = {"Fm": ((0, 0, 10, 10), b"0 0 1 1 re f")}
        shifted = [(b"/Subtype /Form", b"/Matrix [1 0 0 1 0 100] /Subtype /Form")]
        self.kept(b"/Fm Do .9 g 45 532 200 20 re f 0 g\n", forms=form, instead=shifted)

    def test_a_separation_that_shows_ink_at_tint_0_is_not_white(self):
        self.check([b"/Odd cs 0 scn BT /F1 10 Tf 1 0 0 1 50 642 Tm (Steunkleur) Tj ET 0 g\n"], "Steunkleur")

    def test_the_older_fill_operator_paints(self):
        self.check([b"0 0 .6 rg 45 632 200 20 re F 1 g BT /F1 10 Tf 1 0 0 1 50 642 Tm (Wit op blauw) Tj ET 0 g\n"], "Wit op blauw")

    def test_white_letters_on_a_large_letter_are_kept(self):
        self.check([b"BT /F1 200 Tf 1 0 0 1 40 600 Tm (I) Tj ET 1 g BT /F1 8 Tf 1 0 0 1 64 650 Tm (x) Tj ET 0 g\n"], "Ix")

    def test_an_even_odd_hole_and_a_slanted_side_hide_nothing(self):
        self.kept(b".9 g 0 600 400 100 re 45 632 200 20 re f* 0 g\n")
        self.check([UNDER, b".9 g 0 600 400 100 re 45 632 200 20 re f 0 g\n"])
        self.kept(b".9 g 0 640 m 0 700 l 400 700 l h f 0 g\n")  # its box holds the line, the triangle does not

    def test_a_group_painted_as_one_hides_only_when_the_whole_does(self):
        group = [(b"/Subtype /Form", b"/Group << /S /Transparency >> /Subtype /Form")]
        box = {"Fm": ((0, 0, 595, 842), b"/Full gs .9 g " + BOX)}
        for state in (b"/Half", b"/Multiply"):
            with self.subTest(state=state):
                self.kept(b"q " + state + b" gs /Fm Do Q\n", forms=box, instead=group)
        self.check([UNDER, b"q /Fm Do Q\n"], forms=box, instead=group)
        line = {"Fm": ((0, 0, 595, 842), b"BT /F1 10 Tf 1 0 0 1 50 642 Tm (In een vorm) Tj ET")}
        self.check([b"q /None gs /Fm Do Q\n"], forms=line, instead=group)

    def test_a_cover_over_the_middle_of_letters_only_does_not_hide_them_from_the_stored_text(self):
        self.assertEqual(self.stored((50, 200, "HEL"), b"1 0 0 rg 45 643.5 200 3 re f 0 g\n"), "HEL")

    def test_numbers_beyond_any_page_stop_neither_reading(self):
        far = b"1" + b"0" * 400
        self.assertIn(letters(UNDER[2]), letters(self.stored(UNDER, b"0 0 " + far + b" 10 re f 0 0 10000000 0.01 re f\n")))
        self.assertIn(letters(UNDER[2]), letters(pdfwords.read_document(pdf([[UNDER, b"0 0 " + far + b" 10 re f\n"]]))[0].text))

    def test_the_check_draws_a_page_only_so_often(self):
        """What it cannot look at counts as seen: a disagreement, not a letter lost on both sides."""
        raw = pdf([[LINE, UNDER, b"1 g " + BOX + b"0 g\n"]])
        for limit in ("MOST_DRAWINGS", "MOST_PIXELS"):
            with self.subTest(limit=limit), mock.patch.object(pdfwords, limit, 0):
                self.assertIn(UNDER[2], pdfwords.read_document(raw)[0].text)
        self.assertNotIn(UNDER[2], pdfwords.read_document(raw)[0].text)

    def test_the_check_sees_a_letter_of_which_half_shows(self):
        for top, seen in ((641, "HEL"), (647, "")):
            with self.subTest(top=top):
                raw = pdf([[LINE, (50, 200, "HEL"), b".9 g 45 632 200 %d re f 0 g\n" % (top - 632)]])
                self.assertEqual(pdfwords.read_document(raw)[0].text.replace(LINE[2], "").strip(), seen)

    def test_the_check_draws_small_type_again_in_more_dots(self):
        raw = pdf([[LINE, b".9 g BT /F1 2 Tf 1 0 0 1 50 642 Tm (lil) Tj ET 0 g\n"]])
        self.assertIn("lil", pdfwords.read_document(raw)[0].text)


class InkTests(SimpleTestCase):
    def test_what_a_separation_shows_without_ink(self):
        table = {"FunctionType": 0, "BitsPerSample": 8, "Range": [0, 1] * 4}
        self.assertTrue(no_ink("DeviceCMYK", table, bytes(8)))
        self.assertFalse(no_ink("DeviceCMYK", table, b"\0\xff" + bytes(6)))
        self.assertFalse(no_ink("DeviceCMYK", table, b"\0"))
        self.assertFalse(no_ink("DeviceCMYK", {**table, "Encode": [255, 0]}, bytes(8)))
        self.assertTrue(no_ink("DeviceRGB", {**table, "Range": [0, 1] * 3}, b"\xff" * 6))
        self.assertTrue(no_ink("DeviceGray", {"FunctionType": 2, "C0": [1.0]}))
        self.assertFalse(no_ink("DeviceGray", {"FunctionType": 2}))
        self.assertFalse(no_ink("DeviceCMYK", {"FunctionType": 4}))
        self.assertFalse(no_ink("Lab", {"FunctionType": 2, "C0": [1, 1, 1]}))
