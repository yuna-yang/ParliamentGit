"""PDF-11 (pdftext-0.10, pdfium-text-0.3): a letter is stored when a reader of the printed page sees it. Each page is read by
the stored text's reader and by the check's, which decide by different means: from the colours and shapes, in the order
they are painted, and from what changes in the picture of the page when the letters are hidden."""
from django.test import SimpleTestCase

from crosscheck import pdfwords

from .pdf_builder import pdf
from .test_pdftext_painted import painted_text

LINE = (50, 100, "Een gewone regel van de tekst")
UNDER = (50, 200, "Bedekte woorden")
BOX = b"45 632 200 20 re f\n"  # over the line at 200
STATES = ("/ExtGState << /None << /ca 0 /CA 0 >> /Half << /ca .5 >> /Full << /ca 1 /BM /Normal >> /Multiply << /BM /Multiply >> >> "
          "/ColorSpace << /Spot [/Separation /Blauw /DeviceCMYK << /FunctionType 2 /Domain [0 1] /C0 [0 0 0 0] /C1 [1 .5 0 0] /N 1 >>] >>")


def letters(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


def image(x, y, width, height, grey=0x80):
    return b"q %d 0 0 %d %d %d cm BI /W 1 /H 1 /CS /G /BPC 8 ID %c EI Q\n" % (width, height, x, y, grey)


class HiddenTests(SimpleTestCase):
    def check(self, items, *seen, **options):
        raw = pdf([[LINE, *items]], entries=STATES, **options)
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
        raw = pdf([[(50, 200, "1 . . . . 7")]])
        self.assertEqual(painted_text(raw)[0].count("."), 4)
        self.assertEqual(pdfwords.read_document(raw)[0].text.count("."), 4)
