"""Annexes behind a text, treaties, files with several bills, and the names of the reasons why nothing can be compared (fix
item BND-5). The comments name the documents each case stands for."""
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import Bill, NoAnswer, Span
from crosscheck.models import AGREE, UNANSWERED
from crosscheck.rules import bounds as rules

from .test_bounds_edges import CLOSING, COVER, TITLE, article, articles
from .test_stagefinder import blocks


def table(page, first, count=6, language="nl"):
    return [(page, language, f"Tabel {n} " + " ".join(f"cijfer{n}x{k}" for k in range(12))) for n in range(first, first + count)]


MAIN = [*COVER, *TITLE, *articles(5), *CLOSING, (7, "nl", "BIJLAGE BIJ HET WETSONTWERP"), *table(7, 1)]


class AnnexTests(SimpleTestCase):
    TEXT = [*COVER, *articles(5)]

    def start(self, *rows, bill=None):
        return bounds.annex_start(blocks(*rows), bill)

    def test_the_annex_is_what_the_main_document_prints_behind_the_bill(self):  # 56K0216003, 56K1143005, 56K1750004
        bill = Bill(blocks(*MAIN))
        cut = len(self.TEXT)
        self.assertEqual(self.start(*self.TEXT, *table(7, 1), bill=bill), cut)
        # Its heading is printed otherwise, and a part of it was amended.
        self.assertEqual(self.start(*self.TEXT, (7, "nl", "Bijlage 1"), *table(7, 1, 3), *table(8, 50, 3), bill=bill), cut)

    def test_no_annex(self):
        bill = Bill(blocks(*MAIN))
        self.assertIsNone(self.start(*self.TEXT, bill=bill))
        self.assertIsNone(self.start(*self.TEXT, *article(6, 6, 300), bill=bill))  # a new article is in neither part
        self.assertIsNone(self.start(*self.TEXT, *table(5, 1), bill=bill))  # it does not open a page
        self.assertIsNone(self.start(*self.TEXT, *table(7, 1, 1), *articles(8, range(300, 330))[10:], bill=bill))  # one paragraph of many
        self.assertIsNone(self.start(*COVER, *table(5, 1), bill=bill))  # no articles

    def test_without_the_main_document_an_annex_is_in_one_language(self):  # 56K1378028, 56K1531004
        self.assertEqual(self.start(*self.TEXT, *table(7, 1, 14)), len(self.TEXT))
        self.assertIsNone(self.start(*self.TEXT, *table(7, 1, 5)))  # too short to tell
        both = [row for n in range(1, 10) for row in (*table(7, n, 1), *table(7, n, 1, "fr"))]
        self.assertIsNone(self.start(*self.TEXT, *both))

    def test_articles_numbered_again_under_the_heading_of_an_annex(self):  # 56K1634004
        annex = [(7, "nl", "BIJLAGE"), (7, "fr", "ANNEXE"), (7, "nl", "Reglement"), (7, "fr", "Règlement")]
        self.assertEqual(self.start(*self.TEXT, *annex, *articles(7, (100, 200, 300))), len(self.TEXT))
        self.assertIsNone(self.start(*self.TEXT, *annex[2:], *articles(7, (100, 200, 300))))


class TreatyTests(SimpleTestCase):
    TREATY = [(7, "nl", "VERDRAG"), (7, "fr", "TRAITÉ"), *articles(7, (100, 200, 300))]

    def test_the_king_closes_the_bill_and_the_parties_the_treaty(self):  # 56K1130001, 56K1702001, 56K0619001
        bill = [*COVER, *TITLE, *articles(5), *CLOSING]
        alone = bounds.by_article_run(blocks(*bill))
        for line, fr in (("Gedaan te Brussel, 19 oktober 2018", "Fait à Bruxelles, le 19 octobre 2018"), ("Brussel, 19 april 2024", "Bruxelles, le 19 avril 2024")):
            with self.subTest(line=line):
                self.assertEqual(bounds.by_article_run(blocks(*bill, *self.TREATY, (8, "nl", line), (8, "fr", fr))), alone)

    def test_a_draft_the_members_closed_stands_before_the_bill(self):
        closing = [(6, "nl", "Brussel, 12 juni 2025"), (6, "fr", "Bruxelles, le 12 juin 2025")]
        first = [*COVER, *TITLE, *articles(5), *closing]
        rows = [*first, *TITLE, *articles(9), *closing]
        self.assertEqual(bounds.by_article_run(blocks(*rows)).start, len(first) + len(TITLE))
        # Under the heading of an annex the later articles are not the text.
        annexed = [*first, (9, "nl", "Bijlage"), (9, "fr", "Annexe"), *articles(9), *closing]
        self.assertEqual(bounds.by_article_run(blocks(*annexed)), bounds.by_article_run(blocks(*first)))


class NumberedBillsTests(SimpleTestCase):
    def test_a_file_with_two_numbered_bills_answers_for_neither(self):  # 56K1619001 and 56K1620001 are one file
        rows = [*COVER, (4, "nl", "WETSONTWERP (I)"), (4, "fr", "PROJET DE LOI (I)"), *articles(5), *CLOSING, (7, "nl", "WETSONTWERP (II)"), (7, "fr", "PROJET DE LOI (II)"), *articles(7), *CLOSING]
        self.assertEqual(bounds.numbered_bills(blocks(*rows)), {"I", "II"})
        with self.assertRaisesRegex(NoAnswer, "2 numbered bills"):
            bounds.by_article_run(blocks(*rows))
        self.assertEqual(bounds.numbered_bills(blocks((1, "nl", "WETSONTWERP (I)"), (1, "nl", "WETSONTWERP (II)"), *TITLE)), set())


class ReasonTests(SimpleTestCase):
    def verdict(self, text, *others, stages=None, stage=None, label="", main=False, bill=None):
        held = {0: blocks(*text)}
        doc = SimpleNamespace(pk=0, is_main=main, number="001" if main else "004", type_label=label, code_raw="56K0007004", text=SimpleNamespace(snapshot=SimpleNamespace(sha256=""), second_copy_page=None))
        docs = [doc]
        for pk, (number, rows) in enumerate(others, start=1):
            held[pk] = blocks(*rows)
            docs.append(SimpleNamespace(pk=pk, is_main=number == "001", number=number, type_label=""))
        if stage is not None:
            stage = SimpleNamespace(same_as_id=None, from_anchor=held[0][stage[0]].anchor, to_anchor=held[0][stage[1]].anchor, finder_version="test")
        with mock.patch.object(rules.outcome, "load_copy"), mock.patch.object(bounds, "read_bookmarks", return_value=([], 9)):
            return rules.verdict(SimpleNamespace(legislature=56, number=7, title=""), doc, docs, stage, lambda d: held[d.pk], lambda main: bill, stages or {})

    def reason(self, *args, **options):
        row = self.verdict(*args, **options)
        self.assertEqual(row.verdict, UNANSWERED)
        self.assertIn(row.detail["reason_class"], rules.REASONS)
        return row.detail["reason_class"]

    def same(self, said):
        return [(1, "nl", "TEKST AANGENOMEN DOOR DE COMMISSIE"), (2, "nl", "Afkortingen"), (3, "nl", said)]

    def test_the_finders_sentences_have_a_class(self):
        # The finder itself writes the sentences: a change of its words would be seen here.
        self.assertEqual(self.reason(self.same("De tekst aangenomen in tweede lezing is dezelfde als de tekst van de artikelen aangenomen in eerste lezing.")), "ambiguous-pointer")  # 56K1604005
        self.assertEqual(self.reason([*COVER, *TITLE], main=True, label="VERSLAG - KAMER"), "no-text-heading")
        self.assertEqual(self.reason([*COVER, *TITLE], main=True, label="WETSVOORSTEL - KAMER"), "not-found")

    def test_a_pointer_to_a_document_without_a_text(self):  # 56K0530006
        for stages, said in (({}, "target-has-no-text"), ({1: object()}, "pointer-not-stored")):
            with self.subTest(said=said), mock.patch("legislation.stagefinder.find_in_adopted", return_value=SimpleNamespace(same_as="003")):
                self.assertEqual(self.reason(self.same("Dezelfde tekst."), ("003", COVER), stages=stages), said)

    def test_a_partial_pointer(self):  # 56K1378040
        from legislation.stagefinder import NotFound
        with mock.patch("legislation.stagefinder.find_in_adopted", side_effect=NotFound("holds only articles 56 to 88 of the bill, and none of them is printed in it")):
            self.assertEqual(self.reason(self.same("De tekst is dezelfde.")), "partial-pointer")

    def test_a_rewritten_resolution(self):  # 56K0206001
        text = [*COVER, *[(3, language, f"{n}. " + " ".join(f"{word}{n}x{k}" for k in range(14))) for n in range(1, 8) for language, word in (("nl", "woord"), ("fr", "mot"))]]
        other = [*COVER, *table(3, 1), *table(3, 1, 6, "fr")]
        self.assertEqual(self.reason(text, ("002", other), stage=(3, 16)), "rewritten-resolution")

    def test_the_annex_is_taken_off_for_both_ways(self):
        text = [*COVER, *articles(5)]
        rows = [*text, *table(7, 1)]
        row = self.verdict(rows, ("001", MAIN), stage=(3, len(text) - 1), bill=Bill(blocks(*MAIN)))
        self.assertEqual(row.verdict, AGREE, row.summary)
        for method in row.methods[1:3]:
            self.assertEqual(method["answer"]["annex_from"], blocks(*rows)[len(text)].anchor)
            self.assertIn("where the annex behind the text starts", method["shares"])
