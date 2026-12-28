"""The text a PDF declares for its glyphs (/ActualText) is what is stored (fix item PDF-5).

The builder draws each item in its own text object; a space glyph drawn where the next letter stands is how the
Chamber's layout program marks a place where a line may break.
"""
import logging

from django.test import SimpleTestCase

from legislation.pdftext import extract_blocks

from .pdf_builder import declared, pdf, show, text_string, turned, width

X, Y = 50, 300
FILLER = (X, 400, "De Kamer van volksvertegenwoordigers heeft het ontwerp aangenomen.")


def lines(*parts, x=X, y=Y):
    """One line: each part a text, or a (value, glyph text) pair drawn in a sequence that declares `value`; the parts
    follow each other with no space between them."""
    items = []
    for part in parts:
        if isinstance(part, str):
            items.append((x, y, part))
            x += width(part)
        else:
            value, glyphs = part
            items.append(declared(value, (x, y, glyphs)))
            x += width(glyphs)
    return items


def stored(items, **kwargs):
    """The text of the first block of a page that holds `items` above the filler line."""
    _, blocks = extract_blocks(pdf([items + [FILLER]], **kwargs))
    return [b.text for b in blocks if b.role == "body" and b.top < 380]


class DeclaredTextTests(SimpleTestCase):
    def test_a_declared_trema_is_stored_in_its_place(self):
        self.assertEqual(stored(lines("de financi", ("ë", "e"), "le toestand")), ["de financiële toestand"])  # 56K0530004 p.5
        self.assertEqual(stored(lines("de be", ("ë", "e"), "indiging")), ["de beëindiging"])  # 56K0610005, 56K1859001
        self.assertEqual(stored(lines("de co", ("ö", "o"), "rdinatiecel")), ["de coördinatiecel"])  # 56K1766005

    def test_a_declared_case_is_stored(self):
        # small capitals: the font gives the letter of the shape it draws
        self.assertEqual(stored(lines("DE MM. V", ("E", "e"), "rmeersch")), ["DE MM. VErmeersch"])

    def test_a_decomposed_accent_is_stored_composed(self):
        self.assertEqual(stored(lines("la loi modifi", ("é", "é"), "e")), ["la loi modifiée"])

    def test_more_characters_than_glyphs_share_their_box(self):
        self.assertEqual(stored(lines("de con", ("fi", "&"), "rmation")), ["de confirmation"])

    def test_a_declared_space_divides_two_words(self):
        self.assertEqual(stored(lines("wet", ("en de", "&"), "besluit")), ["weten debesluit"])

    def test_fewer_characters_than_glyphs(self):
        # two glyphs declared as one character; the space glyph is drawn where the dot stands
        items = [(X, Y, "Art"), declared(".", (X + width("Art"), Y, " "), (X + width("Art"), Y, "."))]
        self.assertEqual(stored(items), ["Art."])

    def test_a_letter_drawn_twice_within_one_sequence_is_stored_once(self):
        x = X + width("be")
        items = [(X, Y, "be"), declared("ë", (x, Y, "e"), (x + 0.3, Y, "e")), (x + width("e"), Y, "indiging")]
        self.assertEqual(stored(items), ["beëindiging"])

    def test_sideways_text(self):
        # 600: the line reads from y = 600 pt above the foot of the page upwards, above the filler
        frame = 600 + width("de con")
        items = [turned(90, 600, 200, "de con"), declared("fi", turned(90, frame, 200, "&")),
                 turned(90, frame + width("&"), 200, "rmation")]
        self.assertEqual(stored(items), ["de confirmation"])


class InvisibleCharacterTests(SimpleTestCase):
    """A space glyph drawn where the next glyph stands, declared as a character that prints nothing."""

    def joined(self, value):
        x = X + width("wets")
        return stored([(X, Y, "wets"), declared(value, (x, Y, " ")), (x, Y, "voorstel")])

    def test_a_soft_hyphen_or_a_zero_width_character_is_not_stored_and_splits_no_word(self):
        for value in ("\u00ad", "\u200b", "\u200c"):
            with self.subTest(value=ascii(value)):
                self.assertEqual(self.joined(value), ["wetsvoorstel"])

    def test_a_control_character_leaves_the_space(self):
        # a tab mark of the layout program (U+0008, U+0007): no character to store, and the glyph is a space
        for value in ("\x08", "\x07", "\t"):
            with self.subTest(value=ascii(value)):
                self.assertEqual(self.joined(value), ["wets voorstel"])

    def test_a_printed_hyphen_declared_soft_or_non_breaking_stays_a_hyphen(self):
        for value in ("\u00ad", "\u2011"):
            with self.subTest(value=ascii(value)):
                self.assertEqual(stored(lines("Gerechts", (value, "-"), "zaken")), ["Gerechts-zaken"])

    def test_a_soft_hyphen_glyph_declared_a_hyphen(self):
        x = X + width("Nieuw")  # the glyph at 0xAD of the font is as wide as its hyphen
        items = [(X, Y, "Nieuw"), declared("-", (x, Y, "\u00ad")), (x + width("-"), Y, "Vlaamse")]
        self.assertEqual(stored(items), ["Nieuw-Vlaamse"])


class SequenceTests(SimpleTestCase):
    def test_a_property_list_given_by_name(self):
        items = [(X, Y, "de be"), declared("/MC0", (X + width("de be"), Y, "e")), (X + width("de bee"), Y, "indiging")]
        self.assertEqual(stored(items, properties={"MC0": b"<</ActualText %s>>" % text_string("ë")}), ["de beëindiging"])

    def test_a_sequence_in_a_form_with_a_named_list(self):
        ops = show(X, Y, "de be") + declared("/MC0", (X + width("de be"), Y, "e")) + show(X + width("de bee"), Y, "indiging")
        self.assertEqual(stored([b"/Fm0 Do\n"], forms={"Fm0": ((0, 0, 595, 842), ops)},
                                properties={"MC0": b"<</ActualText %s>>" % text_string("ë")}), ["de beëindiging"])

    def test_another_tag_than_span(self):
        items = [(X, Y, "de be"), declared("ë", (X + width("de be"), Y, "e"), tag="Artifact"), (X + width("de bee"), Y, "indiging")]
        self.assertEqual(stored(items), ["de beëindiging"])

    def test_of_nested_sequences_the_outer_one_counts(self):
        x = X + width("de ")
        inner = declared("x", (x, Y, "a"))
        items = [(X, Y, "de "), declared("ë", inner), (x + width("a"), Y, "n")]
        self.assertEqual(stored(items), ["de ën"])

    def test_a_form_cannot_end_a_sequence_opened_outside_it(self):
        ops = b"EMC\n" + show(X + width("de "), Y, "a")
        items = [(X, Y, "de "), declared("ë", b"/Fm0 Do\n"), (X + width("de a"), Y, "n")]
        self.assertEqual(stored(items, forms={"Fm0": ((0, 0, 595, 842), ops)}), ["de ën"])

    def test_a_sequence_without_glyphs_stores_nothing(self):
        with self.assertNoLogs("legislation.pdftext", logging.WARNING):
            self.assertEqual(stored([(X, Y, "de wet"), declared("n")]), ["de wet"])

    def test_letters_that_are_not_painted_get_no_declared_text(self):
        items = [(X, Y, "de wet"), b"3 Tr\n", declared("ë", (X + 100, Y, "e")), b"0 Tr\n"]
        with self.assertNoLogs("legislation.pdftext", logging.WARNING):
            self.assertEqual(stored(items), ["de wet"])


class RefusedTests(SimpleTestCase):
    """The glyphs keep their own text, the file is read, and a warning names the page and the reason."""

    def refused(self, items, reason, expected, **kwargs):
        with self.assertLogs("legislation.pdftext", logging.WARNING) as logs:
            self.assertEqual(stored(items, **kwargs), expected)
        self.assertEqual(len(logs.records), 1)
        self.assertRegex(logs.output[0], rf"p\.1 {reason}")

    def test_values(self):
        for value, reason in (
            (text_string("\ufffd"), "unknown-character"),
            (text_string("\ue001"), "unknown-character"),
            (b"<FEFFD800>", "undecodable"),
            (b"<FEFF00>", "undecodable"),
            (b"(\\177)", "undecodable"),
            (text_string("\u202eab"), "direction-override"),
            (text_string(""), "empty"),
            (b"()", "empty"),
            (b"42", "not-text"),
            (text_string("  "), "erases-text"),
            (text_string("\u00ad"), "erases-text"),
            (text_string("\x08"), "erases-text"),
            (text_string("e" * 60), "too-long"),
        ):
            with self.subTest(value=value[:20]):
                self.refused(lines("de wet", (value, "s"), "voorstel"), reason, ["de wetsvoorstel"])

    def test_a_very_long_string_is_not_decoded(self):
        self.refused(lines("de wet", (text_string("e" * 5000), "s"), "voorstel"), "too-long", ["de wetsvoorstel"])

    def test_characters_that_only_change_places(self):
        with self.assertNoLogs("legislation.pdftext", logging.WARNING):
            self.assertEqual(stored(lines("de wet", (". ", " ."), "voorstel")), ["de wet. voorstel"])

    def test_one_letter_of_two_declared_as_nothing(self):
        for value in ("w\x07", "w\u200b", "w "):
            with self.subTest(value=ascii(value)):
                self.refused(lines("de ", (value, "we"), "t"), "erases-text", ["de wet"])

    def test_one_character_for_a_word(self):
        self.refused(lines("de ", ("x", "wetsvoorstel")), "erases-text", ["de wetsvoorstel"])

    def test_a_named_list_the_page_does_not_hold(self):
        self.refused(lines("de wet", ("/MC9", "s"), "voorstel"), "properties-not-found", ["de wetsvoorstel"])

    def test_a_sequence_that_never_ends(self):
        items = [(X, Y, "de wet"), b"/Span <</ActualText %s>> BDC\n" % text_string("x"), (X + width("de wet"), Y, "svoorstel")]
        with self.assertLogs("legislation.pdftext", logging.WARNING) as logs:
            _, blocks = extract_blocks(pdf([items + [FILLER]]))
        self.assertIn("de wetsvoorstel", [b.text for b in blocks])
        self.assertRegex(logs.output[0], r"p\.1 unclosed")

    def test_other_counts_across_two_lines(self):
        items = [declared("abcdefghij", (X, Y, "wets"), (X, Y + 12, "voorstel"))]
        self.refused(items, "crosses-lines", ["wets\nvoorstel"])

    def test_other_counts_with_only_some_glyphs_painted(self):
        items = [(X, Y, "de "), declared("abc", b"3 Tr\n", (X + 100, Y, "q"), b"0 Tr\n", (X + width("de "), Y, "wet"))]
        self.refused(items, "partly-painted", ["de wet"])
