"""PDF-1 (pdftext-0.3): each painted letter is stored once, and only what is painted on the page."""
from django.test import SimpleTestCase

from legislation.pdftext import EXTRACTOR_VERSION, extract_blocks, painted_page

from .pdf_builder import pdf, show

BODY = [(50, 300, "Het artikel wordt aangevuld met een lid, luidende als volgt in de tekst."),
        (50, 313, "De tekst van het ontwerp wordt niet gewijzigd door de Kamer van volksvertegenwoordigers.")]


def texts(raw):
    _, blocks = extract_blocks(raw)
    return [b.text for b in blocks]


def dropped(raw, page=0):
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(raw)) as doc:
        _, counts = painted_page(doc, doc.pages[page])
    return dict(counts)


def painted_text(raw, page=0):
    """The letters kept on a page, in drawing order, and the count of those left out by reason."""
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(raw)) as doc:
        seen, counts = painted_page(doc, doc.pages[page])
        return "".join(c["text"] for c in seen.chars), dict(counts)


class OnceTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(EXTRACTOR_VERSION, "pdftext-0.3")

    def test_a_word_drawn_twice_for_a_bold_effect_is_stored_once(self):
        """56K0289005 p.1 printed "aammeennddeemmeenntteenn"; the page number in the header came out as "55"."""
        raw = pdf([BODY + [(50, 200, "Amendementen"), (50.3, 200, "Amendementen"), (500, 40, "5"), (500.4, 40, "5")]])
        stored = texts(raw)
        self.assertIn("Amendementen", stored)
        self.assertIn("5", stored)
        self.assertFalse(any("AAmm" in t or "55" in t for t in stored))
        self.assertEqual(dropped(raw)["repeated"], len("Amendementen") + 1)

    def test_a_word_drawn_three_times_is_stored_once(self):
        raw = pdf([BODY + [(50, 200, "centrale"), (50.2, 200, "centrale"), (50.4, 200.2, "centrale")]])
        self.assertIn("centrale", texts(raw))

    def test_letters_of_a_rotated_line_are_never_merged_through_a_chain(self):
        """56K1243001 p.171: in a rotated table every letter of a line has the same x0; pdfplumber's dedupe_chars
        clusters positions transitively and merged two letters 5.6 pt apart through letters of other lines."""
        import io

        import pdfplumber

        rotated = b"BT /F1 10 Tf 0 1 -1 0 100 400 Tm (ee) Tj ET\n" + b"".join(
            b"BT /F1 10 Tf 0 1 -1 0 %d %.1f Tm (e) Tj ET\n" % (150 + 30 * k, 400 + 0.8 * k) for k in range(1, 8))
        raw = pdf([BODY + [rotated]])
        with pdfplumber.open(io.BytesIO(raw)) as doc:
            page = doc.pages[0]
            self.assertEqual(len(page.chars) - len(page.dedupe_chars(tolerance=1).chars), 1)  # the chain merges one
        self.assertEqual(sum(t.count("e") for t in texts(raw)) - sum(t.count("e") for _, _, t in BODY), 9)
        self.assertEqual(dropped(raw)["repeated"], 0)

    def test_two_narrow_letters_in_small_type_stay_two(self):
        """At 4 pt an "l" is 0.9 pt wide: the second "l" of "ll" starts less than 1 pt after the first."""
        raw = pdf([BODY + [b"BT /F1 4 Tf 1 0 0 1 50 642 Tm (Wellicht alleen) Tj ET\n"]])
        self.assertIn("Wellicht alleen", "\n".join(texts(raw)))
        self.assertEqual(dropped(raw)["repeated"], 0)

    def test_the_same_word_twice_on_a_line_is_two_words(self):
        raw = pdf([BODY + [(50, 200, "dat dat")]])
        self.assertIn("dat dat", texts(raw))


class OnThePageTests(SimpleTestCase):
    def test_text_outside_the_page_box_is_not_stored(self):
        """56K1508001 p.31 holds the previous page of the table at x = -519 and -293: four columns, two visible."""
        raw = pdf([BODY + [(-300, 400, "Tekst van de vorige bladzijde"), (650, 420, "Tekst rechts van de bladzijde")]])
        stored = "\n".join(texts(raw))
        self.assertNotIn("vorige", stored)
        self.assertNotIn("rechts", stored)
        self.assertIn("aangevuld", stored)
        self.assertEqual(dropped(raw)["off-page"], len("Tekst van de vorige bladzijde") + len("Tekst rechts van de bladzijde"))  # a space is a char too

    def test_the_crop_box_is_the_page_and_a_letter_on_its_edge_stays(self):
        raw = pdf([BODY + [(50, 760, "Buiten het zichtbare deel"), (35, 200, "Rand")]], cropbox=(40, 100, 555, 800))
        stored = "\n".join(texts(raw))
        self.assertNotIn("zichtbare", stored)  # y from the top 760 is below the crop box (842 - 100 = 742)
        self.assertIn("Rand", stored)  # its first letter starts 5 pt left of the box, its centre lies within 2 pt of it

    def test_the_crop_box_of_a_rotated_page_is_where_its_letters_are(self):
        """pdfminer turns a page by its /Rotate before the letters are placed; the CropBox must be turned the same way,
        not swapped or mirrored. One word lies inside each crop and one outside, at every rotation."""
        cases = {  # crop box in PDF units -> (a place inside it, a place outside it), y from the top of the MediaBox
            (0, 0, 500, 842): ((50, 300), (540, 300)),
            (95, 0, 595, 842): ((150, 300), (20, 300)),
            (0, 0, 595, 700): ((50, 300), (50, 100)),
            (0, 142, 595, 842): ((50, 300), (50, 760)),
        }
        for crop, (inside, outside) in cases.items():
            for rotate in (0, 90, 180, 270):
                with self.subTest(crop=crop, rotate=rotate):
                    kept, counts = painted_text(pdf([[(*inside, "Binnen"), (*outside, "Buiten")]], cropbox=crop, rotate=rotate))
                    self.assertEqual(kept, "Binnen")
                    self.assertEqual(counts["off-page"], len("Buiten"))

    def test_a_crop_box_outside_the_media_box_shows_nothing(self):
        """The page shows only where the two boxes overlap; here they do not, not even between them (x 595 to 700)."""
        kept, counts = painted_text(pdf([[(50, 300, "Nergens"), (630, 300, "Ertussen")]], cropbox=(700, 0, 900, 842)))
        self.assertEqual(kept, "")
        self.assertEqual(counts["off-page"], len("Nergens") + len("Ertussen"))


class PaintedTests(SimpleTestCase):
    def test_invisible_text_is_not_stored_and_the_next_text_keeps_its_place(self):
        hidden = b"BT /F1 10 Tf 3 Tr 1 0 0 1 50 642 Tm (Onzichtbaar) Tj 0 Tr ( zichtbaar) Tj ET\n"
        raw = pdf([BODY + [hidden]])
        _, blocks = extract_blocks(raw)
        line = [b for b in blocks if "zichtbaar" in b.text]
        self.assertEqual([b.text for b in line], ["zichtbaar"])
        self.assertGreater(line[0].x0, 100)  # drawn after the advance of the invisible word, not at its start
        self.assertEqual(dropped(raw)["not-painted"], len("Onzichtbaar"))

    def test_render_mode_7_is_kept_a_gradient_shows_through_it(self):
        """Mode 7 adds the letters to the clipping path; a heading in a colour gradient paints the shading next."""
        raw = pdf([BODY + [b"q BT /F1 10 Tf 7 Tr 1 0 0 1 50 642 Tm (Kop in een verloop) Tj ET /Sh0 sh Q 0 Tr\n"]])
        self.assertIn("Kop in een verloop", "\n".join(texts(raw)))

    def test_text_outside_the_clipping_area_is_not_stored(self):
        """56K1243006 p.10: a pasted annex is clipped to its box; "Nr. 8 van de heer Van Quickenborne" lies below it."""
        clip = b"q 40 450 515 300 re W n\n"  # from 450 to 750 in PDF units: 92 to 392 from the top
        raw = pdf([[clip] + BODY + [(62, 577, "Nr. 8 van de heer Van Quickenborne"), b"Q\n", (62, 700, "Na het knippad")]])
        stored = "\n".join(texts(raw))
        self.assertNotIn("Nr. 8", stored)
        self.assertIn("aangevuld", stored)
        self.assertIn("Na het knippad", stored)  # Q gave the whole page back
        self.assertEqual(dropped(raw)["clipped"], len("Nr. 8 van de heer Van Quickenborne"))

    def test_nested_clips_intersect(self):
        raw = pdf([[b"q 0 400 595 442 re W n q 300 0 295 842 re W n\n", (50, 200, "Links"), (350, 200, "Rechts"), b"Q Q\n"] + BODY])
        stored = "\n".join(texts(raw))
        self.assertNotIn("Links", stored)
        self.assertIn("Rechts", stored)

    def test_a_form_is_clipped_to_its_box_and_to_the_clip_it_is_drawn_in(self):
        form = show(50, 200, "In het vak") + show(50, 600, "Buiten het vak") + show(350, 220, "Rechts in het vak")
        raw = pdf([BODY + [b"q 0 0 300 842 re W n /Fm0 Do Q\n"]], forms={"Fm0": ((0, 400, 595, 842), form)})
        stored = "\n".join(texts(raw))
        self.assertIn("In het vak", stored)
        self.assertNotIn("Buiten", stored)  # 600 from the top is below the form's box (842 - 400 = 442)
        self.assertNotIn("Rechts in", stored)  # right of the clip the form was drawn in

    def test_white_text_on_the_white_page_is_not_stored(self):
        raw = pdf([BODY + [b"1 g\n", (50, 500, "Wit op wit"), b"0 g\n", (50, 520, "Zwart op wit")]])
        stored = "\n".join(texts(raw))
        self.assertNotIn("Wit op wit", stored)
        self.assertIn("Zwart op wit", stored)
        self.assertEqual(dropped(raw)["same-as-background"], len("Wit op wit"))

    def test_white_text_on_a_white_box_is_not_stored_in_any_colour_space(self):
        for white in (b"1 g", b"1 1 1 rg", b"0 0 0 0 k"):
            with self.subTest(white=white):
                raw = pdf([BODY + [b"1 g 40 300 300 40 re f\n", white + b"\n", (50, 520, "Verborgen tekst"), b"0 g\n"]])
                self.assertNotIn("Verborgen", "\n".join(texts(raw)))

    def test_white_text_on_a_dark_box_is_stored(self):
        """The footer of every Chamber page prints white letters on a black box."""
        raw = pdf([BODY + [b"0 0 0 1 k 40 300 300 40 re f\n", b"0 0 0 0 k\n", (50, 520, "Wit op zwart"), b"0 g\n"]])
        self.assertIn("Wit op zwart", "\n".join(texts(raw)))

    def test_white_text_with_a_stroke_is_painted(self):
        raw = pdf([BODY + [b"1 g 0 G 2 Tr\n", (50, 520, "Omlijnde letters"), b"0 Tr 0 g\n"]])
        self.assertIn("Omlijnde letters", "\n".join(texts(raw)))

    def test_white_text_on_a_dark_stroked_bar_is_stored(self):
        """A thick line drawn with S paints a bar as a filled box does; the white heading on it is seen."""
        for bar in (b"0 G 20 w 40 322 m 400 322 l S\n", b"q 2 0 0 2 0 0 cm 0 G 10 w 20 161 m 200 161 l S Q\n"):
            with self.subTest(bar=bar):
                kept, counts = painted_text(pdf([[bar, b"1 g\n", (50, 524, "Witte kop op de balk"), b"0 g\n"]]))
                self.assertEqual(kept, "Witte kop op de balk")
                self.assertEqual(counts.get("same-as-background", 0), 0)

    def test_white_text_inside_a_thin_frame_is_not_stored(self):
        """A stroke paints its line, not what it encloses: white letters inside a black frame lie on the white page."""
        for frame in (b"0 G 0.5 w 40 300 300 40 re S\n", b"0 G 0.5 w 40 300 m 340 300 l 340 340 l 40 340 l h S\n",
                      b"1 G 20 w 40 322 m 400 322 l S\n"):
            with self.subTest(frame=frame):
                kept, counts = painted_text(pdf([[frame, b"1 g\n", (50, 520, "Verborgen in het vak"), b"0 g\n"]]))
                self.assertEqual(kept, "")
                self.assertEqual(counts["same-as-background"], len("Verborgen in het vak"))

    def test_text_on_a_shading_is_stored(self):
        """A shading paints the area it is clipped to: what lies on it is no longer on the white page."""
        raw = pdf([BODY + [b"q 40 300 300 40 re W n /Sh0 sh Q\n", b"1 g\n", (50, 520, "Wit op een verloop"), b"0 g\n"]])
        self.assertIn("Wit op een verloop", "\n".join(texts(raw)))
