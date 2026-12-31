"""PDF-9 (pdftext-0.10): a letter's place comes from its baseline when its font declares a false depth."""
from django.test import SimpleTestCase

from legislation.pdftext import extract_blocks

from .pdf_builder import _esc, pdf
from .test_pdftext_painted import BODY, dropped, painted_text, texts


def font(descent, ascent=750):
    return ("<< /Type /Font /Subtype /TrueType /BaseFont /ABCDEF+Cambria /Encoding /WinAnsiEncoding /FirstChar 32 /LastChar 255 /Widths [%s] /FontDescriptor "
            "<< /Type /FontDescriptor /FontName /ABCDEF+Cambria /Flags 32 /FontBBox [-1475 -2464 2867 3117] /ItalicAngle 0 /Ascent %d /Descent %d /CapHeight 650 "
            "/StemV 80 >> >>") % (" ".join(["500"] * 224), ascent, descent)


def line(x, y, text, name="C1"):
    return b"BT /%s 10 Tf 1 0 0 1 %d %d Tm (%s) Tj ET\n" % (name.encode(), x, 842 - y, _esc(text))


class FalseDepthTests(SimpleTestCase):
    def page(self, descent, *items):
        return pdf([[*items, *BODY]], fonts={"C1": font(descent)})

    def test_text_in_its_clip_is_stored_whatever_depth_the_font_declares(self):
        """56K1766001 p.139: each line is clipped to its own box, and Cambria declares a Descent of -2464."""
        for descent in (-2464, -1100, -739, -222, 0, 222):
            with self.subTest(descent=descent):
                raw = self.page(descent, b"q 40 637 500 14 re W n\n", line(50, 200, "Artikel in Cambria"), b"Q\n")
                self.assertIn("Artikel in Cambria", "\n".join(texts(raw)))
                self.assertEqual(dropped(raw).get("clipped", 0), 0)

    def test_text_outside_its_clip_is_still_left_out(self):
        # The false box of a line under the clip must not fall inside it either.
        raw = self.page(-2464, b"q 40 637 500 14 re W n\n", line(50, 176, "Boven het vak"), line(50, 224, "Onder het vak"), b"Q\n")
        text, counts = painted_text(raw)
        self.assertNotIn("het vak", text)
        self.assertEqual(counts["clipped"], len("Boven het vak") + len("Onder het vak"))

    def test_words_in_two_fonts_on_one_baseline_are_one_line(self):
        raw = pdf([[line(50, 200, "Het"), (75, 200, "artikel"), line(120, 200, "vervalt."), *BODY]], fonts={"C1": font(-2464)})
        _, blocks = extract_blocks(raw)
        self.assertIn("Het artikel vervalt.", [b.text for b in blocks])

    def test_the_limit_and_the_depth_that_stands_in(self):
        for descent, box in ((-500, (195.0, 205.0)), (-501, (192.5, 202.5)), (-2464, (192.5, 202.5))):
            with self.subTest(descent=descent):
                _, blocks = extract_blocks(self.page(descent, line(50, 200, "Artikel in Cambria")))
                found = next(b for b in blocks if "Cambria" in b.text)
                self.assertEqual((found.top, found.bottom), box)
