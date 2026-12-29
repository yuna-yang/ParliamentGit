"""Heading forms the passage reader still missed (change read-point-headings): the points of an article taken by turns,
a list of numbers over two lines, a second number behind a slash, "Art" without its dot, and a note on the article of
another act. Every text here is made up after a form met in the stored documents of legislature 56."""
from django.test import SimpleTestCase

from legislation.passages import article_key, articles_of, heading_lines, opening_article, read_heading
from legislation.reports import named_articles

from .test_missed_headings import under
from .test_passages_sections import blocks


class PointTests(SimpleTestCase):
    def test_points_and_letters_are_no_articles(self):
        for line, articles in (("Art. 2, 1° en 2°", ("2",)),
                               ("Art. 1er, 2 °", ("1",)),
                               ("Artikel 4, a)", ("4",)),
                               ("Art. 3.1°", ("3",)),
                               ("Art. 32, 3° en 33, 1°", ("32", "33")),
                               ("Art. 32, 1° et 2°, et 33, 2°", ("32", "33")),
                               ("Art. 54 tot 58, 72, 2°, 83 en 84", ("54", "55", "56", "57", "58", "72", "83", "84"))):
            with self.subTest(line=line):
                heading = read_heading(line)
                self.assertEqual((heading.articles, heading.printed), (articles, line))

    def test_what_is_left_unread(self):
        for line in ("Art. 1, § 1",  # the articles of an agreement or of another act
                     "Art. 102, § 1, WIB 92",
                     "Artikel 1:",  # a commentary on an agreement
                     "Artikel 171, 3°, van het WIB 92.",
                     "Artikel 2, nr. 3/2",
                     "Art. 4, a) (wijzigingen aan artikel 3.98, § 3 BW)",
                     "Art. 131 tot 13 5",
                     "Art. 5, 1° en 2",  # a point that lost its sign
                     "Art. 4, 1° tot 6"):
            with self.subTest(line=line):
                self.assertIsNone(read_heading(line))


class NoteAndSpellingTests(SimpleTestCase):
    def test_a_note_on_another_article_is_not_read_as_one(self):
        for line, articles in (("Art. 7 (artikel 197 van het koninklijk besluit)", ("7",)),
                               ("Art. 7 (article 197 de l’arrêté royal)", ("7",)),
                               ("Artikel 2 (dat artikel 3 wordt)", ("2",)),
                               ("Article 2 (devenant 3)", ("2",))):
            with self.subTest(line=line):
                self.assertEqual(read_heading(line).articles, articles)

    def test_art_without_its_dot_and_a_spaced_slash(self):
        self.assertEqual(read_heading("Art 4").articles, ("4",))
        self.assertEqual(read_heading("Art 35 tot 38").articles, ("35", "36", "37", "38"))
        self.assertEqual(read_heading("Art. 2 /1 (nouveau)").articles, ("2/1",))

    def test_a_second_number_behind_a_slash(self):
        self.assertEqual(read_heading("Art. 17/2/1 (nieuw)").articles, ("17/2/1",))
        self.assertEqual(article_key("17/2/1er"), "17/2/1")
        self.assertEqual(named_articles("L'article 17/2/1 est adopté."), ("17/2/1",))

    def test_a_bill_may_open_a_paragraph_with_such_a_number(self):
        paragraphs = ["Art. 17. Texte.", "Art. 17/2. Texte.", "Art. 17/2/1. Texte.", "Art. 18. Texte."]
        self.assertEqual(opening_article(paragraphs[2]), "17/2/1")
        self.assertEqual(articles_of(paragraphs), ["17", "17/2", "17/2/1", "18"])


class WrappedListTests(SimpleTestCase):
    TEXT = "Art. 10, 11, 11bis,\n12 en 13\nDeze artikelen behoeven geen commentaar."

    def test_a_list_that_breaks_off_on_a_comma_is_one_heading(self):
        found = heading_lines(blocks((2, "nl", self.TEXT))[0])
        self.assertEqual([(n, h.articles, h.lines) for n, h in found], [(0, ("10", "11", "11bis", "12", "13"), 2)])

    def test_the_passage_under_it_begins_with_both_lines(self):
        rows = blocks((2, "nl", "Art. 8 en 9\nTekst."), (2, "nl", self.TEXT))
        self.assertEqual([lines for _, _, lines in under(rows)], [["Art. 8 en 9", "Tekst."], self.TEXT.split("\n")])

    def test_a_next_line_that_is_more_than_numbers_is_not_joined(self):
        for text in ("Art. 10,\n12 maanden na de bekendmaking.", "Art. 10,\nhet tweede lid."):
            with self.subTest(text=text):
                self.assertEqual(heading_lines(blocks((2, "nl", text))[0]), [])
