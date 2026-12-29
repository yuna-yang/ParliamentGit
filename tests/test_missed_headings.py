"""Two heading forms the passage reader missed (change read-missed-article-headings): French "(nouveaux)" and the line
"Opschrift" / "Intitulé". Every text here is made up after a form met in the stored reports of legislature 56."""
from django.test import SimpleTestCase

from legislation.passages import find_passages, heading_lines, passage_lines, read_heading

from .test_passages_sections import blocks
from .test_reports_read_in_full import read


def under(rows):
    """(language, heading, printed lines) of every passage of the blocks."""
    return [(p.language, p.heading.printed, [line for _, text in passage_lines(rows, p) for line in text.split("\n")])
            for p in find_passages(rows, 0, len(rows) - 1)]


def votes(out):
    """(sentence, heading of its passage or None) of a report reading."""
    return [(vote.sentence, None if held is None else out.passages[held][1].heading.printed) for _, held, vote in out.votes]


class NouveauxTests(SimpleTestCase):
    def test_a_note_in_the_plural_belongs_to_the_heading(self):
        self.assertEqual(read_heading("Art. 8/1 et 8/2 (nouveaux)").articles, ("8/1", "8/2"))
        heading = read_heading("Articles 10/4 à 10/7 (nouveaux)")
        self.assertEqual((heading.articles, heading.ends_only), (("10/4", "10/7"), True))
        self.assertEqual(read_heading("Art. 37 à 39 (nouveaux)").articles, ("37", "38", "39"))
        self.assertEqual([h.articles for _, h in heading_lines(blocks((2, "fr", "Art. 2.11 et 2.12 (nouveaux)"))[0], dotted=True)], [("2.11", "2.12")])

    def test_a_withdrawal_after_it_stands_under_the_new_articles(self):
        out = read(("fr", "III. — VOTES"), ("fr", "Art. 8\nL'article 8 est adopté à l'unanimité."),
                   ("fr", "Art. 8/1 et 8/2 (nouveaux)\nL'amendement n° 3 est retiré."))
        self.assertEqual(votes(out)[1], ("L'amendement n° 3 est retiré.", "Art. 8/1 et 8/2 (nouveaux)"))


class TitleLineTests(SimpleTestCase):
    def test_a_title_line_ends_the_passage_of_its_language(self):
        rows = blocks((2, "nl", "Art. 108"), (2, "fr", "Art. 108"), (2, "nl", "Opschrift"), (2, "fr", "Intitulé"),
                      (2, "nl", "Er zijn geen opmerkingen."), (2, "nl", "Art. 109\nTekst."))
        self.assertEqual(under(rows), [("nl", "Art. 108", ["Art. 108"]), ("fr", "Art. 108", ["Art. 108"]), ("nl", "Art. 109", ["Art. 109", "Tekst."])])

    def test_a_title_line_behind_a_heading_in_the_same_block(self):
        for line in ("OPSCHRIFT", "Opschrift (nieuw)", "Opschrift."):
            with self.subTest(line=line):
                rows = blocks((2, "nl", f"Art. 41\nGeen opmerkingen.\n{line}\nDe heer Tester dient amendement nr. 8 in."))
                self.assertEqual(under(rows), [("nl", "Art. 41", ["Art. 41", "Geen opmerkingen."])])

    def test_a_title_line_before_the_line_of_asterisks_of_its_block(self):
        out = read(("nl", "III. — STEMMINGEN"), ("nl", "Art. 2"),
                   ("nl", "Tekst.\nOpschrift\nAmendement nr. 2 wordt eenparig aangenomen.\n* * *\nHet gehele wetsvoorstel wordt eenparig aangenomen."))
        self.assertEqual([p.end_line for _, p in out.passages], [1])
        self.assertEqual([held for _, held in votes(out)], [None, None])

    def test_a_title_line_in_a_block_without_a_language_ends_the_passages(self):
        rows = blocks((2, "nl", "Art. 15"), (2, "fr", "Art. 15"), (2, "und", "Opschrift\nIntitulé\nOver het opschrift."))
        self.assertEqual([lines for _, _, lines in under(rows)], [["Art. 15"], ["Art. 15"]])

    def test_a_wrapped_sentence_or_a_chapter_title_ends_nothing(self):
        for text in ("Zie het\nopschrift van die afdeling.", "opschrift.", "Intitulé\nde la loi est modifié.", "Het amendement wijzigt het,\nOpschrift",
                     "Opschrift hoofdstuk 21", "Opschrift van de wet"):
            with self.subTest(text=text):
                rows = blocks((2, "nl", "Art. 3"), (2, "nl", text), (2, "nl", "Meer tekst."))
                self.assertIn("Meer tekst.", under(rows)[0][2])

    def test_a_vote_after_a_title_line_stands_under_no_article(self):
        out = read(("nl", "III. — STEMMINGEN"),
                   ("nl", "Art. 108\nArtikel 108 wordt aangenomen met 11 stemmen en 4 onthoudingen.\nOpschrift\n"
                          "Vervolgens dient de heer Tester amendement nr. 21 in, dat vervolgens wordt ingetrokken."),
                   ("fr", "Art. 108"), ("fr", "Intitulé"), ("fr", "M. Tester répond que l'amendement n° 21 est retiré."))
        self.assertEqual([held for _, held in votes(out)], ["Art. 108", None, None])
        self.assertNotIn("Opschrift", " ".join(sentence for sentence, _ in votes(out)))
