"""Heading forms the passage reader missed (change read-repeated-art-headings): "art." repeated in a list or a range, "1er"
behind a slash, and a heading broken inside its bracket. Every text here is made up after a form met in the stored
documents of legislature 56."""
from django.test import SimpleTestCase

from legislation.passages import article_key, heading_lines, opening_article, read_heading

from .test_missed_headings import under, votes
from .test_passages_sections import blocks
from .test_reports_read_in_full import read


class RepeatedWordTests(SimpleTestCase):
    def test_a_range_or_a_list_may_repeat_the_word(self):
        for line, articles in (("Art. 4 (nouveau) à art. 6 (nouveau)", ("4", "5", "6")),
                               ("Art. 4 (nieuw) tot art. 6 (nieuw)", ("4", "5", "6")),
                               ("Art. 26 (vroeger art. 18) en art. 27 (nieuw)", ("26", "27")),
                               ("Art. 20 (vroeger art. 13) en art. 21 (vroeger 14)", ("20", "21")),
                               ("Art. 9 et Art. 10", ("9", "10")),
                               ("Article 9 et article 10.", ("9", "10")),
                               ("Art. 1er/1 et art. 1er/2 (nouveaux)", ("1/1", "1/2"))):
            with self.subTest(line=line):
                self.assertEqual(read_heading(line).articles, articles)
        heading = read_heading("Art. 84/1 (nouveau) à art. 84/7 (nouveau)")
        self.assertEqual((heading.articles, heading.ends_only), (("84/1", "84/7"), True))
        self.assertEqual(read_heading("Art. 7.2.6 tot art. 7.2.10", dotted=True).articles, ("7.2.6", "7.2.10"))

    def test_a_sentence_is_still_no_heading(self):
        for line in ("artikel 93 en artikel 107.", "Artikel 93 en artikel 107 van het ontwerp.", "Art. 9 en de art. 10", "Art. 5 tot art."):
            with self.subTest(line=line):
                self.assertIsNone(read_heading(line))

    def test_what_follows_stands_under_the_new_heading(self):
        rows = blocks((2, "fr", "Art. 1er\nTexte."), (2, "fr", "Art. 1er/1 et art. 1er/2 (nouveaux)\nSuite."))
        self.assertEqual([lines for _, _, lines in under(rows)], [["Art. 1er", "Texte."], ["Art. 1er/1 et art. 1er/2 (nouveaux)", "Suite."]])


class SlashSuffixTests(SimpleTestCase):
    def test_the_suffix_is_no_part_of_the_key(self):
        self.assertEqual(read_heading("Art. 121/1er (nouveau)").articles, ("121/1",))
        self.assertEqual(article_key("92/1er"), "92/1")
        self.assertEqual(article_key("1er/1"), "1/1")
        self.assertEqual(article_key("5/2bis"), "5/2bis")
        self.assertEqual(read_heading("Art. 15/2decies en 15/3").articles, ("15/2decies", "15/3"))
        self.assertEqual(opening_article("Art. 92/1er. Le Roi fixe les modalités."), "92/1")

    def test_a_vote_that_names_such_a_number(self):
        out = read(("fr", "III. — VOTES"), ("fr", "Art. 121/1er (nouveau)\nL'article 121/1er est adopté à l'unanimité."))
        self.assertEqual(votes(out), [("L'article 121/1er est adopté à l'unanimité.", "Art. 121/1er (nouveau)")])


class WrappedHeadingTests(SimpleTestCase):
    TEXT = "Art. 126 (vroeger art. 100) en art. 127 (vroeger\nart. 101)\nDe artikelen 126 tot 127 worden eenparig aangenomen."

    def test_a_heading_broken_inside_its_bracket_is_one_heading(self):
        found = heading_lines(blocks((2, "nl", self.TEXT))[0], dotted=True)
        self.assertEqual([(n, h.articles, h.lines) for n, h in found], [(0, ("126", "127"), 2)])
        self.assertEqual(heading_lines(blocks((2, "nl", self.TEXT))[0]), [], "the readers of main documents read one line")

    def test_the_vote_under_it_does_not_begin_with_its_second_line(self):
        out = read(("nl", "III. — STEMMINGEN"), ("nl", "Art. 115\nTekst."), ("nl", self.TEXT))
        self.assertEqual(votes(out), [("De artikelen 126 tot 127 worden eenparig aangenomen.",
                                       "Art. 126 (vroeger art. 100) en art. 127 (vroeger art. 101)")])

    def test_an_open_bracket_alone_opens_nothing(self):
        for text in ("Art. 5 (zie\nhierboven) is aangenomen.", "Art. 5 (vroeger\nart. 4)\nvan de wet.", "Art. 9.1.20. (Omvang) en art. 9.1.21. (Pluraliteit\nvan borgen)\nTekst."):
            with self.subTest(text=text):
                self.assertEqual(heading_lines(blocks((2, "nl", text))[0], dotted=True), [])
