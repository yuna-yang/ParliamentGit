"""Where a text was amended at its first or last article, shared wording gives a range and confirms nothing there (fix
item BND-3). Every document is built here; the comments name the documents each case stands for."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import NoAnswer, Span
from crosscheck.models import AGREE, DISAGREE, UNANSWERED
from crosscheck.rules import bounds as rules

from .test_bounds_edges import ADDRESS, CLOSING, COVER, TITLE, article, articles
from .test_stagefinder import blocks

REWORDED = [(5, "nl", "De Koning stelt bij een in Ministerraad overlegd besluit de datum van inwerkingtreding van deze bepalingen vast."),
            (5, "fr", "Le Roi fixe, par un arrêté délibéré en Conseil des ministres, la date de l'entrée en vigueur de ces dispositions.")]


class RangeTests(SimpleTestCase):
    def shared(self, rows, other):
        return bounds.by_alignment(blocks(*rows), blocks(*COVER, *other))

    def test_the_same_text_has_no_range(self):
        found = self.shared([*COVER, *TITLE, *articles(5), *CLOSING], articles(3))
        self.assertEqual((found.span, found.first, found.last), (Span(5, 16), (5, 5), (16, 16)))

    def test_behind_an_amended_last_article_the_text_ends_anywhere_before_the_dating_line(self):
        # 56K0191001, 56K1562001. The held heading "Art. 3" inside the tail does not close the range.
        found = self.shared([*COVER, *TITLE, *articles(5, (100, 200)), *article(5, 3, 1)[:2], *REWORDED, *CLOSING], articles(3))
        self.assertEqual((found.first, found.last), ((5, 5), (12, 16)))

    def test_before_the_run_what_is_not_held_may_belong_to_the_text_up_to_the_edge(self):
        # 56K1872003: the title of the first chapter was reworded.
        chapter = [(3, "nl", "HOOFDSTUK 1"), (3, "fr", "CHAPITRE 1ER"), (3, "nl", "Voorafgaande bepaling over de bevoegdheid"), (3, "fr", "Disposition préliminaire sur la compétence")]
        other = [*chapter[:2], (3, "nl", "Algemene bepaling"), (3, "fr", "Disposition générale"), *articles(3)]
        found = self.shared([*COVER, *TITLE, *chapter, *articles(5), *CLOSING], other)
        self.assertEqual((found.span.start, found.first), (9, (5, 9)))
        first = [(5, "nl", "Art. 1. " + " ".join(f"woord{n}" for n in range(60)))]  # the first article itself, rewritten at length
        found = self.shared([*COVER, *TITLE, *first, *articles(5)[4:], *CLOSING], articles(3))
        self.assertEqual(found.first, (5, 6))

    def test_short_held_paragraphs_at_the_very_end_leave_no_range(self):
        lands = [(5, "nl", f"België land{n}") for n in range(20)]
        found = self.shared([*COVER, *TITLE, *articles(5), *lands, *CLOSING], [*articles(3), *lands])
        self.assertEqual(found.last, (36, 36))

    def test_long_amended_articles_split_one_text_which_may_start_at_the_first_run(self):
        # 56K0191007, 56K0272006: the first and the last articles are held, those between were rewritten.
        middle = [(5, language, text + " " + " ".join(f"{word}{n}" for n in range(120))) for language, word in (("nl", "nieuw"), ("fr", "nouveau")) for text in ("Art. 3",)]
        found = self.shared([*COVER, *TITLE, *articles(5, (100, 200)), *middle, *articles(5, (300, 400, 500, 600)), *CLOSING], [*articles(3, (100, 200)), *articles(3, (300, 400, 500, 600))])
        self.assertEqual((found.span.start, found.first[0]), (15, 5))


def request(n):
    return [(3, "nl", f"{n}. vraagt de federale regering werk te maken van maatregel {n * 7} uit het verslag;"),
            (3, "fr", f"{n}. demande au gouvernement fédéral de mettre en œuvre la mesure {n * 7} du rapport;")]


SAME = [row for n in range(1, 5) for row in request(n)]


class VerdictTests(SimpleTestCase):
    """The rule on an adopted text of which the stored version is given; nothing is read from a database."""

    def verdict(self, rows, other, first, last, *, main=None, extra=()):
        doc, docs = SimpleNamespace(pk=0, is_main=main is not None, number="004", type_label="", text=main, code_raw="56K0007001"), []
        held = {0: blocks(*rows)}
        for pk, text in enumerate((other, *extra), start=1):
            held[pk] = blocks(*COVER, *text)
            docs.append(SimpleNamespace(pk=pk, is_main=False, number=f"00{pk}", type_label=""))
        stage = SimpleNamespace(same_as_id=None, from_anchor=held[0][first].anchor, to_anchor=held[0][last].anchor, finder_version="test")
        return rules.verdict(None, doc, [doc, *docs], stage, lambda d: held[d.pk], lambda main: None, {})

    AMENDED = [*COVER, *articles(5, (100, 200)), *article(5, 3, 1)[:2], *REWORDED]  # blocks 3 to 14
    OTHER = articles(3)

    def test_two_ways_give_the_paragraphs_and_the_range_allows_them(self):
        row = self.verdict(self.AMENDED, self.OTHER, 3, 14)
        self.assertEqual((row.verdict, row.detail["unconfirmed_blocks"]), (AGREE, [0, 4]))
        self.assertEqual(row.detail["paragraph_methods"], 2)  # the shared wording is not counted among those that agree
        self.assertTrue(row.summary.startswith("2 methods give the same first and last paragraph."), row.summary)
        self.assertIn("cannot say where the text ends, because the words there are not shared: it allows the last paragraph", row.summary)
        answer = next(m for m in row.methods if m["name"] == rules.SHARED_WORDING)["answer"]
        self.assertIn("to_range", answer)
        self.assertNotIn("from_range", answer)

    def test_a_version_that_ends_before_the_range_or_behind_it_is_a_disagreement(self):
        # 6: a version cut short inside wording that both documents hold.
        row = self.verdict(self.AMENDED, self.OTHER, 3, 6)
        self.assertEqual(row.verdict, DISAGREE)
        self.assertIn(rules.SHARED_WORDING, row.detail["beyond_tolerance"])
        behind = self.verdict([*self.AMENDED, *CLOSING, (7, "nl", "Een bijlage die alleen hier staat.")], self.OTHER, 3, 19)
        self.assertEqual(behind.verdict, DISAGREE)
        self.assertIn(rules.SHARED_WORDING, behind.detail["beyond_tolerance"])

    def test_a_version_that_stops_where_the_shared_words_stop_is_not_confirmed(self):
        rows = [*COVER, *ADDRESS, *SAME, *REWORDED]
        row = self.verdict(rows, [*SAME, *request(9)], 5, 12)
        self.assertEqual((row.verdict, row.detail["reason_class"]), (UNANSWERED, "amended-edge"))

    def test_a_start_outside_its_range_is_a_difference(self):
        rows = [*COVER, (3, "nl", "Een regel uit de toelichting"), *ADDRESS, *REWORDED, *SAME]
        row = self.verdict(rows, SAME, 3, len(rows) - 1)
        self.assertEqual((row.verdict, row.detail["beyond_tolerance"]), (DISAGREE, [rules.SHARED_WORDING]))
        self.assertEqual(self.verdict(rows, SAME, 6, len(rows) - 1).verdict, UNANSWERED)

    def test_a_start_below_a_rewritten_first_paragraph_is_not_confirmed(self):
        # The first request was rewritten at length; a version that starts at the second one is wrong, and nothing here may agree with it.
        first = [(3, language, "1. " + " ".join(f"{word}{n}" for n in range(40))) for language, word in (("nl", "woord"), ("fr", "mot"))]
        for start in (5, 7):
            with self.subTest(start=start):
                row = self.verdict([*COVER, *ADDRESS, *first, *SAME], SAME, start, 14)
                self.assertEqual((row.verdict, row.detail["reason_class"]), (UNANSWERED, "amended-edge"))

    def test_a_range_does_not_make_the_others_agree(self):
        # The first way ends too early, the articles run to the end, the shared wording allows only that end: one method against one.
        row = self.verdict(self.AMENDED, self.OTHER, 3, 9)
        self.assertEqual(row.verdict, DISAGREE)
        self.assertNotIn("alone", row.detail)

    def test_a_bookmark_is_compared_with_the_range(self):
        # The first article was rewritten at length; the shared run opens a page later than the bill.
        new = [(5, language, f"{heading} " + " ".join(f"{word}{n}" for n in range(60))) for language, heading, word in (("nl", "Artikel 1", "nieuw"), ("fr", "Article 1er", "nouveau"))]
        rows = [*COVER, *TITLE, *articles(5, (100, 200)), *[(5, a, b.replace("Artikel 1", "Art. 3").replace("Article 1er", "Art. 3")) for _, a, b in new],
                *articles(6, (1, 2, 3, 400, 500, 600))[12:], (6, "nl", "Gegeven te Brussel, 18 mei 2026"), (6, "fr", "Donné à Bruxelles, le 18 mai 2026")]
        text = SimpleNamespace(snapshot=SimpleNamespace(sha256=""), second_copy_page=None)
        with mock.patch.object(rules.outcome, "load_copy"), mock.patch.object(bounds, "read_bookmarks", return_value=([("W7_PRJ", 4)], 6)):
            row = self.verdict(rows, [*articles(3, (100, 200)), *articles(3, (1, 2, 3, 400, 500, 600))[12:]], 5, 26, main=text)
        self.assertEqual(row.verdict, AGREE, row.summary)

    def test_the_one_way_without_which_the_others_agree_is_named(self):
        # The same text in both documents; the stored version misses the last article.
        row = self.verdict([*COVER, *articles(5)], self.OTHER, 3, 10)
        self.assertEqual((row.verdict, row.detail["alone"]), (DISAGREE, "headings and closing lines"))

    def test_without_a_run_of_articles_a_range_confirms_nothing(self):
        # 56K1158001, 56K0129001: a resolution of which the last request was rewritten.
        rows = [*COVER, *ADDRESS, *SAME, *REWORDED]
        row = self.verdict(rows, [*SAME, *request(9)], 5, 14)
        self.assertEqual((row.verdict, row.detail["reason_class"], row.detail["unconfirmed_blocks"]), (UNANSWERED, "amended-edge", [0, 2]))
        self.assertIn("amended-edge", rules.REASONS)
        exact = self.verdict([*COVER, *ADDRESS, *SAME], SAME, 5, 12)
        self.assertEqual((exact.verdict, exact.detail["last_paragraph_rests_on"]), (AGREE, "end-of-document"), exact.summary)  # 001 has no stored version
        self.assertTrue(exact.summary.startswith("2 methods give the same first and last paragraph. No second method confirms the last"), exact.summary)
        self.assertEqual(self.verdict(rows, [*SAME, *request(9)], 5, 8).verdict, DISAGREE)

    def test_below_a_chapter_heading_the_open_end_is_said_too(self):
        chapter = [(5, "nl", "HOOFDSTUK 1"), (5, "fr", "CHAPITRE 1ER"), (5, "nl", "Algemene bepaling"), (5, "fr", "Disposition générale")]
        row = self.verdict([*COVER, *chapter, *self.AMENDED[3:]], [*chapter, *self.OTHER], 3, 18)
        self.assertEqual(row.verdict, AGREE)
        self.assertIn("cannot say where the text ends", row.summary)
        self.assertNotIn(f"{rules.SHARED_WORDING} gives the same", row.summary)

    def test_a_main_document_is_compared_with_every_adopted_text(self):
        # 56K0909001, 56K0637004: the first adopted text holds one part of the articles only.
        rows = [*COVER, *TITLE, *articles(5, (100, 200, 300, 400)), *CLOSING]
        text = SimpleNamespace(snapshot=SimpleNamespace(sha256=""), second_copy_page=None)
        with mock.patch.object(rules.outcome, "load_copy", side_effect=NoAnswer("no file here")):
            row = self.verdict(rows, articles(3, (100, 200)), 5, 20, main=text, extra=[articles(3, (100, 200, 300, 400))[8:]])
        answer = next(m for m in row.methods if m["name"] == rules.SHARED_WORDING)["answer"]
        self.assertEqual((answer["from_index"], answer["to_index"], answer["aligned_with"]), (5, 20, "documents 001, 002"))
        self.assertEqual(row.verdict, AGREE)
