"""PDF-13 (pdfium-text-0.3): the check's own reading of a letter drawn twice and of a sign whose glyph has no shape."""

from django.test import SimpleTestCase

from crosscheck import pdfwords
from crosscheck.pdfwords import SIGN

from .pdf_builder import declared, embedded_font, pdf, text_string


def read(*items):
    return pdfwords.read_document(pdf([[(50, 100, "Een gewone regel van de tekst"), *items]]))[0]


class RepeatTests(SimpleTestCase):
    def test_a_line_drawn_again_beside_itself_is_read_once_with_its_narrow_letters(self):
        """56K1223001 p.8: the "I" of a footer drawn twice for weight overlaps its copy by less than 80 %."""
        page = read((50, 200, "Illinois III"), (50.6, 200, "Illinois III"))
        self.assertEqual(page.text.count("I"), 4)
        self.assertEqual(page.text.count("Illinois"), 1)

    def test_a_letter_that_two_crossing_texts_share_is_read_twice(self):
        """56K1606001 p.17: a heading over another text; where both have the same letter at one spot, both are printed."""
        page = read((50, 200, "HAH"), (51, 200, "NAN"))  # nearer than a point, PDFium itself gives one of them
        self.assertEqual([page.text.count(c) for c in "HNA"], [2, 2, 2])
        self.assertNotIn("repeated", page.left_out)

    def test_a_letter_alone_in_its_text_object_drawn_again_is_read_once(self):
        self.assertEqual(read((50, 200, "Q"), (50, 200, "Q")).text.count("Q"), 1)

    def test_the_same_letter_in_another_size_is_no_repeat(self):
        page = read((50, 200, "QQ"), b"BT /F1 14 Tf 1 0 0 1 48.4 640.6 Tm (Q) Tj ET\n")
        self.assertEqual(page.text.count("Q"), 3)

    def test_what_tells_a_repeat_from_two_texts(self):
        def text(*items):
            return read(*items).text.split("tekst")[1].strip()
        # a narrow letter drawn again just beside itself overlaps the first by little
        self.assertEqual(text((50, 200, "i"), (50.9, 200, "i")), "i")
        # one letter over the other in type nearly as large
        self.assertEqual(text((50, 200, "Q"), b"BT /F1 13 Tf 1 0 0 1 48.8 641 Tm (Q) Tj ET\n"), "QQ")
        # the first letters coincide, the next ones do not: two texts
        self.assertEqual(text((50, 200, "AH"), (51, 200, "AN")), "AHAN")

    def test_double_letters_of_a_word_are_no_repeats(self):
        self.assertIn("Illegaal", read((50, 200, "Illegaal")).text)


class SignTests(SimpleTestCase):
    """PDFium leaves a glyph without a shape out of its text (56K1402003 p.6: the "₂" of "CO₂")."""
    BEFORE, AFTER = "uitstoot van CO", " in de lucht"

    def compare(self, second, *stored):
        count = pdfwords.compare_page(list(stored), second)
        return count.only_stored, count.only_second, count.apart, count.signs

    def test_a_glyph_without_a_shape_leaves_a_sign_in_its_place(self):
        font = embedded_font([b"", b""], names={1: "₂"})
        blank = b"BT /S 10 Tf 1 0 0 1 130 642 Tm <0001> Tj ET\n"
        raw = [pdf([[(50, 200, self.BEFORE), item, (140, 200, "in de lucht")]], fonts={"S": font}) for item in (blank, declared(text_string("₂"), blank))]
        silent, named = (pdfwords.read_document(r)[0].text for r in raw)
        self.assertRegex(silent, "CO *" + SIGN)
        self.assertRegex(named, "CO *₂")

    def test_a_sign_is_the_letter_that_the_stored_line_has_there(self):
        self.assertEqual(self.compare(self.BEFORE + SIGN + self.AFTER, self.BEFORE + "₂" + self.AFTER), (0, 0, 0, 1))

    def test_a_missing_letter_without_a_sign_still_counts(self):
        self.assertEqual(self.compare(self.BEFORE + self.AFTER, self.BEFORE + "₂" + self.AFTER), (1, 0, 1, 0))

    def test_a_sign_answers_for_its_own_place_only(self):
        second = self.BEFORE + SIGN + self.AFTER + "\n" + "een andere regel zonder teken"
        self.assertEqual(self.compare(second, self.BEFORE + "₂" + self.AFTER, "een andere regel³ zonder teken"), (1, 0, 1, 1))

    def test_a_sign_answers_for_one_letter(self):
        self.assertEqual(self.compare(self.BEFORE + SIGN + self.AFTER, self.BEFORE + "₂₃" + self.AFTER), (2, 0, 1, 0))

    def test_a_stored_line_answers_for_one_sign(self):
        """56K1244006 p.36: "145²⁶ van dit" and "145²⁷ van dit", the second of them with a declared text."""
        second = "bepaald in artikel 145²" + SIGN + " van dit Wetboek\nbepaald in artikel 145²⁷ van dit Wetboek"
        self.assertEqual(self.compare(second, "bepaald in artikel 145²⁶ van dit Wetboek", "bepaald in artikel 145²⁷ van dit Wetboek"), (0, 0, 0, 1))
        self.assertEqual(self.compare(second, "bepaald in artikel 145²⁷ van dit Wetboek"), (0, 33, 0, 0))

    def test_a_letter_that_is_given_elsewhere_does_not_answer_for_a_sign(self):
        """56K1076001 p.40: PDFium gives a letter where it is drawn, later than the line, and a space without a name in the line."""
        second = "de landen Argentinië" + SIGN + " Australië en Oostenrijk\n1"
        self.assertEqual(self.compare(second, "de landen Argentinië¹ Australië en Oostenrijk"), (0, 0, 1, 0))

    def test_a_sign_answers_for_raised_and_lowered_letters_only(self):
        """A space is drawn without a shape too: it must not excuse a letter that the stored text has wrong."""
        for stored in ("7", "a"):
            self.assertEqual(self.compare(self.BEFORE + SIGN + self.AFTER, self.BEFORE + stored + self.AFTER), (1, 0, 1, 0))
        page = read((50, 200, self.BEFORE), b"BT /F1 10 Tf 1 0 0 1 130 642 Tm ( ) Tj ET\n", (140, 200, "in de lucht"))
        count = pdfwords.compare_page(["Een gewone regel van de tekst", self.BEFORE + "7" + self.AFTER], page)
        self.assertEqual((count.only_stored, count.apart, count.signs), (1, 1, 0))

    def test_a_sign_drawn_elsewhere_on_the_page_answers_for_nothing(self):
        font = embedded_font([b"", b""], names={1: "₂"})
        texts = []
        for x, y in ((130, 642), (400, 142)):
            blank = b"BT /S 10 Tf 1 0 0 1 %d %d Tm <0001> Tj ET\n" % (x, y)
            texts.append(pdfwords.read_document(pdf([[(50, 200, self.BEFORE), blank, (140, 200, "in de lucht")]], fonts={"S": font}))[0].text)
        self.assertEqual([SIGN in text for text in texts], [True, False])

    def test_a_declared_text_is_read_once(self):
        font = embedded_font([b"", b""], names={1: "₂"})
        one, two = (b"BT /S 10 Tf 1 0 0 1 %d 642 Tm <0001> Tj ET\n" % x for x in (130, 134))
        line = (50, 200, self.BEFORE)
        for items, inside, times in (([line, declared(text_string("₂₇"), one, two)], "₂₇", 1), ([declared(text_string("uitstoot van CO₂"), line, one)], "₂", 1)):
            text = pdfwords.read_document(pdf([[*items, (140, 200, "in de lucht")]], fonts={"S": font}))[0].text
            self.assertEqual((text.count(inside), text.count("CO")), (times, 1))

    def test_a_declared_text_is_read_in_each_of_its_codes(self):
        font = embedded_font([b"", b""], names={1: "₂"})
        blank = b"BT /S 10 Tf 1 0 0 1 130 642 Tm <0001> Tj ET\n"
        for value in (b"(2)", b"<EFBBBF32>", b"<FEFF0032>"):
            text = pdfwords.read_document(pdf([[(50, 200, self.BEFORE), declared(value, blank), (140, 200, "in de lucht")]], fonts={"S": font}))[0].text
            self.assertRegex(text, "CO *2 *in")

    def test_many_signs_cost_no_more_than_the_page(self):
        import time
        start = time.process_time()
        self.compare(("abcdefgh" + SIGN) * 4000, "abcdefgh₂" * 3999 + "x³")
        self.assertLess(time.process_time() - start, 5)

    def test_a_sign_with_too_few_letters_around_it_names_nothing(self):
        self.assertEqual(self.compare("CO" + SIGN, "CO₂"), (1, 0, 0, 0))

    def test_a_sign_with_letters_on_its_two_sides_equal_to_the_stored_ones_adds_nothing(self):
        self.assertEqual(self.compare(self.BEFORE + SIGN + self.AFTER, self.BEFORE + self.AFTER), (0, 0, 0, 0))
