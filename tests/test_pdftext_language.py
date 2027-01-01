"""The language of a column whose own text does not tell it (fix item PDF-18): legislation.pdftext._columns_by_neighbours."""
from dataclasses import replace

from django.test import SimpleTestCase

from legislation.pdftext import BlockRec, _columns_by_neighbours, detect_language, extract_blocks

from .pdf_builder import pdf

NL = "De bepalingen van deze wet zijn van toepassing op de aanvragen die na de inwerkingtreding worden ingediend."
FR = "Les dispositions de la présente loi sont applicables aux demandes qui sont introduites après l'entrée en vigueur."
OTHER_NL = "Het verslag van het Hof stelt vast dat de dienstverlener de kosten niet op tijd aan de politie heeft gemeld."
OTHER_FR = "Le rapport de la Cour constate que le prestataire n'a pas communiqué les coûts à la police dans les délais."


def page(number, left, right, role="body", turn=0):
    """The blocks of a page with two columns, as the step for one page leaves them: each with the language of its words."""
    return [BlockRec(page=number, band=1, column=c, columns=2, role=role, text=text, language=detect_language(text),
                     x0=60 + 260 * c, top=100 + 40 * n, x1=290 + 260 * c, bottom=130 + 40 * n, rotation=turn)
            for c, texts in enumerate((left, right)) for n, text in enumerate(texts)]


def lower(blocks):
    """These blocks as the second band of their page."""
    return [replace(b, band=2) for b in blocks]


def languages(blocks, number):
    """The languages of the blocks of a page, for each of its two columns."""
    return tuple([b.language for b in blocks if b.page == number and b.column == c] for c in (0, 1))


class NeighbourTests(SimpleTestCase):
    def read(self, *pages):
        blocks = [b for p in pages for b in p]
        _columns_by_neighbours(blocks)
        return blocks

    def test_a_french_column_that_quotes_dutch_stays_french(self):
        """56K1930001 p.146: half of the French column quotes Dutch articles; their numbers had no language."""
        found = self.read(page(1, [NL], [FR]), page(2, [NL], [FR, "Art. 3", NL]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["fr", "fr", "fr"]))

    def test_footnotes_speak_as_the_text_does(self):
        """A note tells the language of its column and takes it, as before it had a role of its own (PDF-19)."""
        note = {"role": "footnote"}
        found = self.read(page(1, [NL], [FR], **note), page(2, [NL], ["Art. 3"], **note), page(3, [NL], [FR], **note))
        self.assertEqual(languages(found, 2), (["nl"], ["fr"]))

    def test_no_side_is_dutch_by_itself(self):
        found = self.read(page(1, [FR], [NL]), page(2, [FR, "Art. 3", NL], [NL]), page(3, [FR], [NL]))
        self.assertEqual(languages(found, 2), (["fr", "fr", "fr"], ["nl"]))

    def test_one_language_in_both_columns_stays(self):
        """A coordinated text: the law as it stands beside the law as it would be."""
        found = self.read(page(1, [NL], [NL]), page(2, [NL], ["Art. 3"]), page(3, [NL], [NL]), page(4, [FR], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["nl"]))

    def test_neighbours_that_differ_decide_nothing(self):
        found = self.read(page(1, [NL], [NL]), page(2, [NL], ["Art. 3"]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["und"]))

    def test_the_other_column_must_agree_with_the_neighbours(self):
        found = self.read(page(1, [NL], [FR]), page(2, [FR], ["Art. 3"]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["fr"], ["und"]))

    def test_two_columns_that_do_not_tell_need_pages_on_both_sides(self):
        self.assertEqual(languages(self.read(page(1, [NL], [FR]), page(2, [NL, NL, FR], [FR, FR, NL])), 2),
                         (["nl", "nl", "fr"], ["fr", "fr", "nl"]))
        found = self.read(page(1, [NL], [FR]), page(2, [NL, NL, FR, "Art. 3"], [FR, FR, NL]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"] * 4, ["fr"] * 3))

    def test_words_that_fit_the_columns_turned_about_decide_nothing(self):
        """Page 2 of 56K0288001: the abbreviations stand the other way round from the pages after it."""
        about = [FR, FR, NL], [NL, NL, FR]
        found = self.read(page(1, [NL], [FR]), page(2, *about), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["fr", "fr", "nl"], ["nl", "nl", "fr"]))

    def test_columns_without_words_of_a_language_stay_undetermined(self):
        found = self.read(page(1, [NL], [FR]), page(2, ["MR"], ["PS"]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["und"], ["und"]))

    def test_article_numbers_alone_in_a_text_of_one_language(self):
        """56K1235001 p.192: a coordinated text, whose page holds only article numbers in its two columns."""
        for text, language in ((NL, "nl"), (FR, "fr")):
            found = self.read(page(1, [text], [text]), page(2, ["Art. 5."], ["Art. 5."]), page(3, [text], [text]))
            self.assertEqual(languages(found, 2), ([language], [language]))
        found = self.read(page(1, [NL], [NL]), page(2, ["Art. 5."], ["Art. 5.", FR[:38]]), page(3, [NL], [NL]))
        self.assertNotIn("nl", sum(languages(found, 2), []))

    def test_a_quotation_that_fills_both_columns_beside_it_says_nothing_of_other_words(self):
        """56K1846001 p.84: the pages around it quote a French text in both columns; the Dutch column stays Dutch."""
        for left in ([NL] * 9 + [FR], [NL, NL, FR]):
            found = self.read(page(1, [FR], [FR]), page(2, left, [FR]), page(3, [FR], [FR]))
            self.assertEqual(languages(found, 2)[0][0], "nl")
        found = self.read(page(1, [FR], [FR]), page(2, [NL, NL, FR], [FR]), lower(page(2, ["Art. 3"], [])), page(3, [FR], [FR]))
        self.assertEqual(languages(found, 2)[0][-1], "und")

    def test_a_table_in_one_language_across_both_columns_keeps_its_language(self):
        """56K1864001 p.9: a Dutch table over the whole width of a page with two languages above it."""
        table = lower(page(2, [NL], [OTHER_NL, "23 %"]))
        found = self.read(page(1, [NL], [FR]), page(2, [NL], [FR, "Art. 3"]), table, page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl", "nl"], ["fr", "fr", "nl", "und"]))

    def test_cells_that_hold_both_languages_keep_them(self):
        """56K0225001 p.4: each cell of a table gives its text in Dutch and then in French."""
        cells = [NL, OTHER_FR], [OTHER_NL, FR, FR[:70]]
        before = languages(page(2, *cells), 2)
        found = self.read(page(1, [NL], [FR]), page(2, *cells), lower(page(2, ["23 %"], [])), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (before[0] + ["und"], before[1]))

    def test_a_name_or_words_in_quotation_marks_make_no_other_language(self):
        """56K0369003 p.6: a French heading with a Dutch name; 56K0459003 p.4: a Dutch instruction that quotes French."""
        heading = "N° 6 de M. Van Quickenborne et Mme Van Hoof"
        found = self.read(page(1, [NL], [FR]), page(2, [NL], [FR, heading]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["fr", "fr"]))
        instruction = "De woorden “dans le cas où la demande est introduite par les parents” vervangen."
        self.assertEqual(detect_language(instruction), "fr")
        found = self.read(page(1, [NL], [FR]), page(2, [NL, OTHER_NL, instruction], [FR, OTHER_FR]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"] * 3, ["fr"] * 2))

    def test_letters_set_apart_make_no_other_language(self):
        """56K1038001 p.26: a Dutch word whose letters stand apart; 56K1278001 p.164: "d" and "l" alone are French words."""
        word = "va st l e g g i n g s k r e d i e te n en d"
        self.assertEqual(detect_language(word), "fr")
        found = self.read(page(1, [NL], [FR]), page(2, [NL, word], [FR]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl", "nl"], ["fr"]))

    def test_a_quotation_may_stand_on_the_page_before_in_the_other_column(self):
        found = self.read(page(1, [NL], [FR]), page(2, [NL, OTHER_NL], [FR]), page(3, [NL], [FR, "Art. 3", OTHER_NL]),
                          page(4, [NL], [FR]))
        self.assertEqual(languages(found, 3)[1], ["fr"] * 3)

    def test_first_is_no_dutch_word(self):
        """56K0743008 p.117: a French table of article numbers was told Dutch by the "er" of "1er"."""
        self.assertEqual(detect_language("1649bis, § 1er, 1°\n1649ter, § 1er, 2°\n1649ter, § 1er, 3°"), "und")

    def test_the_step_is_part_of_reading_a_file(self):
        def lines(x, text):
            words = text.split()
            return [(x, 120 + 12 * n, " ".join(words[4 * n:4 * n + 4])) for n in range((len(words) + 3) // 4)]
        full = lines(60, NL) + lines(320, FR)
        _, blocks = extract_blocks(pdf([full, lines(60, NL) + [(320, 120 + 12 * n, f"Art. {n}, 1 et 2") for n in range(5)], full]))
        self.assertEqual({b.language for b in blocks if b.page == 2 and "Art." in b.text}, {"fr"})

    def test_one_page_beside_it_needs_words_of_the_language_in_the_column(self):
        found = self.read(page(1, [NL], [FR]), page(2, [NL], ["Art. 3"]), page(3, [NL], ["Art. 4", NL, FR]))
        self.assertEqual([languages(found, n)[1] for n in (2, 3)], [["und"], ["fr"] * 3])

    def test_a_page_too_far_away_says_nothing(self):
        for number, language in ((4, "fr"), (5, "und")):
            found = self.read(page(1, [NL], [FR]), page(number, [NL], ["Art. 3", NL, FR]))
            self.assertEqual(languages(found, number)[1][0], language)

    def test_an_answer_is_no_evidence_for_the_next_page(self):
        between = [page(n, [NL], ["Art. 3", NL, FR]) for n in range(2, 8)]
        found = self.read(page(1, [NL], [FR]), *between)
        self.assertEqual([languages(found, n)[1][0] for n in range(2, 8)], ["fr", "fr", "fr", "und", "und", "und"])

    def test_a_column_told_by_a_long_quotation_is_corrected_where_it_holds_its_own_language(self):
        """56K0913001 p.68: both columns quote a Dutch judgment at length; the French one goes on in French."""
        found = self.read(page(1, [NL], [FR]), page(2, [NL], ["Art. 3"] + [NL] * 9 + [FR]), page(3, [NL], [FR]))
        self.assertEqual(set(languages(found, 2)[1]), {"fr"})

    def test_a_column_that_holds_only_the_quotation_keeps_its_language(self):
        found = self.read(page(1, [NL], [FR]), page(2, [NL], [NL, NL]), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["nl", "nl"]))

    def test_a_passage_without_letters_follows_its_column(self):
        unread = page(2, [], ["the font of this passage gives no letters (font A)"], role="not-text")
        found = self.read(page(1, [NL], [FR]), page(2, [NL], ["Art. 3"]), unread, page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2)[1], ["fr", "fr"])

    def test_upright_pages_say_nothing_about_turned_text(self):
        found = self.read(page(1, [NL], [FR]), page(2, [NL], ["Art. 3"], turn=90), page(3, [NL], [FR]))
        self.assertEqual(languages(found, 2), (["nl"], ["und"]))
