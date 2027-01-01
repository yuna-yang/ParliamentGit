"""Annexes behind a text, treaties, files with several bills, and the names of the reasons why nothing can be compared (fix
item BND-5). The comments name the documents each case stands for."""
import re
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from crosscheck import bounds
from crosscheck.bounds import Bill, NoAnswer, Span
from crosscheck.models import AGREE, DISAGREE, UNANSWERED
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
        self.assertIsNone(self.start(*COVER, *table(5, 1), bill=bill))  # no articles
        self.assertIsNone(self.start(*self.TEXT, *table(7, 1, 1), *table(7, 70, 6), bill=bill))  # one paragraph of seven

    def test_what_the_bill_prints_too_is_no_annex(self):
        shared = table(5, 80, 3)  # a table inside the bill, which its memorandum of tables behind it repeats
        bill = Bill(blocks(*COVER, *TITLE, *articles(5), *shared, *CLOSING, *shared, *table(7, 1)))
        self.assertIsNone(self.start(*self.TEXT, *[(6, language, text) for _, language, text in shared], bill=bill))

    def test_the_last_article_of_the_text_is_never_an_annex(self):
        treaty = [(8, "nl", "Dit Verdrag treedt in werking op 1 januari 2026."), (8, "fr", "Le présent Traité entre en vigueur le 1er janvier 2026.")]
        bill = Bill(blocks(*MAIN, *treaty))
        new = [(7, "nl", "Art. 4"), (7, "fr", "Art. 4"), (7, "nl", "Deze wet treedt in werking op 1 januari 2026."), (7, "fr", "La présente loi entre en vigueur le 1er janvier 2026.")]
        text = [*COVER, *articles(5, (1, 2, 3))]
        self.assertIsNone(self.start(*text, *new, bill=bill))
        # Its end on the next page resembles the treaty too, in the middle of a sentence or not.
        self.assertIsNone(self.start(*text, *new[:3], (8, "fr", new[3][2]), bill=Bill(blocks(*MAIN, *treaty, (9, "nl", new[2][2])))))
        self.assertIsNone(self.start(*text, *new[:2], *table(7, 90, 1), (8, "nl", "deze wet treedt in werking op 1 januari 2026."), bill=bill))

    def test_the_heading_of_an_annex_opens_it(self):  # 56K1378028, 56K1531004, 56K1634004; their main documents are not stored or not read
        cut = len(self.TEXT)
        for heading in ("BIJLAGE", "ANNEXE 1", "Bijlage 1 bij boek VII van het Wetboek van economisch recht", "Bijlage 1."):
            with self.subTest(heading=heading):
                self.assertEqual(self.start(*self.TEXT, (7, "nl", heading), *articles(7, (100, 200, 300))), cut)
        for sentence in ("Bijlage 1 bij dezelfde wet wordt vervangen als volgt:", "Bijlage 1 bij dezelfde wet wordt opgeheven.", "De bijlage"):
            with self.subTest(sentence=sentence):
                self.assertIsNone(self.start(*self.TEXT, (7, "nl", sentence), *table(7, 1)))
        self.assertIsNone(self.start(*self.TEXT, (5, "nl", "BIJLAGE"), *table(5, 1)))  # it does not open a page
        # An annex replaced inside article 3: the articles go on behind it.
        self.assertIsNone(self.start(*COVER, *articles(5, (1, 2, 3)), (7, "nl", "BIJLAGE"), *article(8, 4, 4)))

    def test_tables_behind_the_text_are_told_by_their_figures(self):  # 56K0530004, 56K0714006, 56K0853007, 56K1279007
        figures = [(8, "und", f"Kredieten {n} 12.000 13.500 -4,5") for n in range(300)]
        title = (7, "nl", "OVERZICHT VAN DE KREDIETEN")
        cut = len(self.TEXT)
        self.assertEqual(self.start(*self.TEXT, title, *figures), cut)
        self.assertIsNone(self.start(*self.TEXT, title, *figures[:20]))  # the end of an article with some amounts
        self.assertIsNone(self.start(*self.TEXT, title, *[(8, "nl", f"In punt {n} wordt het bedrag van 5.000 euro telkens vervangen door een ander.") for n in range(300)]))
        self.assertIsNone(self.start(*self.TEXT, *[(5, "und", t) for _, _, t in figures]))  # they open no page

    def test_an_annex_starts_at_its_heading_where_its_first_pages_were_amended(self):
        rows = [*self.TEXT, (7, "nl", "Bijlage 1"), *table(7, 50), *table(8, 1)]
        self.assertEqual(self.start(*rows, bill=Bill(blocks(*MAIN))), len(self.TEXT))


class TreatyTests(SimpleTestCase):
    TREATY = [(7, "nl", "VERDRAG"), (7, "fr", "TRAITÉ"), *articles(7, (100, 200, 300))]

    def test_the_king_closes_the_bill_and_the_parties_the_treaty(self):  # 56K1130001, 56K1702001, 56K0619001
        bill = [*COVER, *TITLE, *articles(5), *CLOSING]
        alone = bounds.by_article_run(blocks(*bill))
        for line, fr in (("Gedaan te Brussel, 19 oktober 2018", "Fait à Bruxelles, le 19 octobre 2018"), ("Brussel, 19 april 2024", "Bruxelles, le 19 avril 2024")):
            with self.subTest(line=line):
                self.assertEqual(bounds.by_article_run(blocks(*bill, *self.TREATY, (8, "nl", line), (8, "fr", fr))), alone)

    def test_the_kings_line_run_into_the_last_article(self):
        def text(page, line, fr):
            rows = articles(page)
            return [*TITLE, *rows[:-2], (page, "nl", rows[-2][2] + " " + line), (page, "fr", rows[-1][2] + " " + fr)]
        draft = [*COVER, *TITLE, *articles(3), (3, "nl", "Gegeven te Brussel, 2 mei 2025"), (3, "fr", "Donné à Bruxelles, le 2 mai 2025")]
        bill = text(5, "Gegeven te Brussel, 18 mei 2026.", "Donné à Bruxelles, le 18 mai 2026.")
        start = len(draft) + len(TITLE)
        self.assertEqual(bounds.by_article_run(blocks(*draft, *bill)), Span(start, len(draft) + len(bill) - 1))
        treaty = [*self.TREATY, (8, "nl", "Gedaan te Brussel, 19 oktober 2018"), (8, "fr", "Fait à Bruxelles, le 19 octobre 2018")]
        self.assertEqual(bounds.by_article_run(blocks(*draft, *bill, *treaty)), Span(start, len(draft) + len(bill) - 1))

    def test_a_decree_the_king_closed_in_an_annex(self):
        bill = [*COVER, *TITLE, *articles(5), *CLOSING]
        rows = [*bill, (7, "nl", "BIJLAGE"), (7, "fr", "ANNEXE"), *articles(7), *CLOSING]
        self.assertEqual(bounds.by_article_run(blocks(*rows)), bounds.by_article_run(blocks(*bill)))

    def test_a_draft_the_members_closed_stands_before_the_bill(self):
        closing = [(6, "nl", "Brussel, 12 juni 2025"), (6, "fr", "Bruxelles, le 12 juin 2025")]
        first = [*COVER, *TITLE, *articles(5), *closing]
        rows = [*first, *TITLE, *articles(9), *closing]
        self.assertEqual(bounds.by_article_run(blocks(*rows)).start, len(first) + len(TITLE))
        # Under the heading of an annex the later articles are not the text.
        annexed = [*first, (9, "nl", "Bijlage"), (9, "fr", "Annexe"), *articles(9), *closing]
        self.assertEqual(bounds.by_article_run(blocks(*annexed)), bounds.by_article_run(blocks(*first)))


class SecondProposalTests(SimpleTestCase):
    DATES = [(5, "nl", "8 juni 2026"), (5, "fr", "8 juin 2026"), (5, "nl", "Ann Example (N-VA)")]

    def span(self, *between):
        return bounds.by_article_run(blocks(*COVER, *articles(5), *self.DATES, *between, *articles(9), *self.DATES))

    def test_an_explanatory_text_behind_a_signed_proposal_introduces_another(self):  # 56K1634001
        self.assertEqual(self.span((6, "nl", "TOELICHTING"), (6, "fr", "DÉVELOPPEMENTS")), Span(len(COVER), len(COVER) + len(articles(5)) - 1))

    def test_without_one_the_last_signed_text_counts(self):  # 56K0272001, 56K0980001, 56K1346001
        self.assertGreater(self.span((6, "nl", "WETSVOORSTEL")).start, len(COVER) + len(articles(5)))


class WordingTests(SimpleTestCase):
    def test_holds_says_what_score_says(self):
        wording = bounds.Wording(blocks(*MAIN))
        for _, _, text in [*MAIN, *article(5, 4, 9), (1, "nl", ""), (1, "nl", "BIJLAGE"), (1, "nl", "17 0 0 0 0 42"), (1, "nl", "Tabel 1 cijfer1x0 cijfer1x1 iets anders hier")]:
            with self.subTest(text=text[:40]):
                self.assertEqual(wording.holds(text), wording.score(text)[0] > 0)


class NumberedBillsTests(SimpleTestCase):
    def test_a_file_with_two_numbered_bills_answers_for_neither(self):  # 56K1619001 and 56K1620001 are one file
        rows = [*COVER, (4, "nl", "WETSONTWERP (I)"), (4, "fr", "PROJET DE LOI (I)"), *articles(5), *CLOSING, (7, "nl", "WETSONTWERP (II)"), (7, "fr", "PROJET DE LOI (II)"), *articles(7), *CLOSING]
        self.assertEqual(bounds.numbered_bills(blocks(*rows)), {"I", "II"})
        with self.assertRaisesRegex(NoAnswer, "2 numbered bills"):
            bounds.by_article_run(blocks(*rows))
        self.assertEqual(bounds.numbered_bills(blocks((1, "nl", "WETSONTWERP (I)"), (1, "nl", "WETSONTWERP (II)"), *TITLE)), set())


class RowCase(SimpleTestCase):
    """ends: {number of another document: (index of the first, of the last block of its stored version)}."""
    def verdict(self, text, *others, stages=None, stage=None, label="", main=False, bill=None, ends=None):
        held = {0: blocks(*text)}
        doc = SimpleNamespace(pk=0, is_main=main, number="001" if main else "004", type_label=label, code_raw="56K0007004", text=SimpleNamespace(snapshot=SimpleNamespace(sha256=""), second_copy_page=None))
        docs = [doc]
        for pk, (number, rows) in enumerate(others, start=1):
            held[pk] = blocks(*rows)
            docs.append(SimpleNamespace(pk=pk, is_main=number == "001", number=number, type_label=""))
        stored = {doc.pk: SimpleNamespace(same_as_id=None, from_anchor=held[doc.pk][ends[doc.number][0]].anchor, to_anchor=held[doc.pk][ends[doc.number][1]].anchor)
                  for doc in docs if doc.number in (ends or {})}
        if stage is not None:
            stage = SimpleNamespace(same_as_id=None, from_anchor=held[0][stage[0]].anchor, to_anchor=held[0][stage[1]].anchor, finder_version="test")
        with mock.patch.object(rules.outcome, "load_copy"), mock.patch.object(bounds, "read_bookmarks", return_value=([], 9)):
            return rules.verdict(SimpleNamespace(legislature=56, number=7, title=""), doc, docs, stage, lambda d: held[d.pk], lambda main: bill, stages or stored)


class ReasonTests(RowCase):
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
        with mock.patch("legislation.stagefinder.find_in_adopted", side_effect=NotFound("holds only articles 56 to 88 of the bill, and none of them is printed in it", "partial-pointer")):
            self.assertEqual(self.reason(self.same("De tekst is dezelfde.")), "partial-pointer")

    def test_a_rewritten_resolution(self):  # 56K0206001
        text = [*COVER, *[(3, language, f"{n}. " + " ".join(f"{word}{n}x{k}" for k in range(14))) for n in range(1, 8) for language, word in (("nl", "woord"), ("fr", "mot"))]]
        other = [*COVER, *table(3, 1), *table(3, 1, 6, "fr")]
        self.assertEqual(self.reason(text, ("002", other), stage=(3, 16)), "rewritten-resolution")

    def test_only_a_text_without_any_article_is_a_rewritten_resolution(self):
        prose = [(3, language, f"{n}. " + " ".join(f"{word}{n}x{k}" for k in range(14))) for n in range(1, 8) for language, word in (("nl", "woord"), ("fr", "mot"))]
        other = [*COVER, *table(3, 1), *table(3, 1, 6, "fr")]
        self.assertEqual(self.reason([*COVER, *prose, (3, "nl", "Art. 2"), (3, "fr", "Art. 2")], ("002", other), stage=(3, 18)), "only-first-way")  # "Artike1 1" was misread
        self.assertEqual(self.reason([*COVER, *prose], ("002", [*COVER, (3, "nl", "Dezelfde tekst.")]), stage=(3, 16)), "only-first-way")  # nothing to compare with
        self.assertEqual(self.reason([*COVER, *prose], stage=(3, 16)), "only-first-way")

    def test_the_bookmarks_of_a_file_with_two_numbered_bills(self):
        rows = [*COVER, (4, "nl", "WETSONTWERP (I)"), *articles(5), *CLOSING, (7, "nl", "WETSONTWERP (II)"), *articles(7), *CLOSING]
        row = self.verdict(rows, stage=(4, 15), main=True)
        self.assertIn("2 numbered bills", next(m for m in row.methods if m["name"] == "bookmarks of the PDF")["reason"])

    def test_no_second_method_for_the_last_paragraph(self):
        text = [*COVER, *articles(5)]
        # The document ends with its text, and no other document prints it: one assumption, made twice.
        row = self.verdict(text, stage=(3, len(text) - 1))
        self.assertEqual((row.verdict, row.detail["last_paragraph_rests_on"]), (AGREE, "end-of-document"), row.summary)
        self.assertIn("No second method confirms the last paragraph", row.summary)
        # Another version that ends with the same paragraph confirms it: at a closing line, or at the end of its document.
        last = len(text) - 1
        row = self.verdict(text, ("001", MAIN), stage=(3, last), ends={"001": (5, 16)})
        self.assertNotIn("last_paragraph_rests_on", row.detail, row.summary)
        self.assertEqual(row.detail["ends_like"], "001")
        self.assertIn("Document 001 ends with the same paragraph", row.summary)
        # Two documents that both only stop there do not confirm each other (56K0416005, 56K0416008).
        row = self.verdict(text, ("003", text), stage=(3, last), ends={"003": (3, last)})
        self.assertEqual((row.detail["last_paragraph_rests_on"], row.detail["ends_like"]), ("end-of-another-document", "003"), row.summary)
        # Nor does a document whose version ends elsewhere, or that has none (56K1531004 beside 56K1531007).
        for ends in ({"001": (5, 12)}, {}):
            row = self.verdict(text, ("001", MAIN), stage=(3, last), ends=ends)
            self.assertEqual((row.detail["last_paragraph_rests_on"], row.detail.get("ends_like")), ("end-of-document", None), row.summary)
        # One that prints the paragraph and goes on does not (56K1066004).
        row = self.verdict(text, ("001", [*COVER, *TITLE, *articles(5, (100, 200, 300, 400)), *CLOSING]), stage=(3, last), ends={"001": (5, 20)})
        self.assertEqual((row.verdict, row.detail.get("last_paragraph_rests_on")), (AGREE, "end-of-document"), row.summary)
        # Only the heading of the annex, which every method reads.
        annexed = [*text, (7, "nl", "BIJLAGE"), *article(7, 1, 90)]
        row = self.verdict(annexed, ("003", text), stage=(3, last), ends={"003": (3, last)})
        self.assertNotIn("last_paragraph_rests_on", row.detail, row.summary)  # 003 ends there without an annex (56K1399003)
        self.assertTrue(row.detail["annex_counts_once"])
        self.assertIn("they count as one method", row.summary)
        row = self.verdict(annexed, ("003", annexed), stage=(3, last), ends={"003": (3, last)})  # both stop at the same heading
        self.assertEqual((row.verdict, row.detail["last_paragraph_rests_on"]), (AGREE, "annex-heading"), row.summary)
        # A closing line.
        row = self.verdict(MAIN, stage=(5, 16), main=True)
        self.assertEqual(row.verdict, AGREE, row.summary)
        self.assertNotIn("last_paragraph_rests_on", row.detail)

    def test_each_language_ends_where_it_ends(self):  # 56K0272001
        together, last_page = articles(5)[:8], article(6, 3, 300)  # the last page is stored column by column
        dutch = [*together, *(r for r in last_page if r[1] == "nl")]
        french = [r for r in last_page if r[1] == "fr"]
        rows = [*COVER, *TITLE, *dutch, (6, "nl", "2 september 2024"), *french, (6, "fr", "2 septembre 2024"), (6, "nl", "Ann Example (PS)")]
        bl, last = blocks(*rows), len(rows) - 3
        row = self.verdict(rows, stage=(5, last), main=True)
        self.assertEqual(row.verdict, AGREE, row.summary)
        date = bl[5 + len(dutch)].anchor
        self.assertEqual(row.detail["left_out"], [date])
        self.assertEqual(row.detail["ends_by_language"], {"nl": [bl[4 + len(dutch)].anchor] * 2, "fr": [bl[last].anchor] * 2})
        self.assertIn(date, row.summary)
        with mock.patch("legislation.stagefinder._DATE", re.compile("never")):  # the site would show the date as text
            row = self.verdict(rows, stage=(5, last), main=True)
        self.assertEqual(row.verdict, DISAGREE)
        self.assertIn("in Dutch the stored version ends at", row.summary)

    RECITALS = [row for letter in ("A", "B", "C") for row in ((3, "nl", f"{letter}. gelet op {letter};"), (3, "fr", f"{letter}. vu {letter};"))]
    REQUESTS = [(3, "nl", "verzoekt de regering:"), (3, "fr", "demande au gouvernement:"), (3, "nl", "1. iets te doen;"), (3, "fr", "1. de faire;"), (3, "nl", "2. twee dingen te doen:"),
                (3, "fr", "2. de faire deux choses:"), (3, "nl", "2.1. eerst dit;"), (3, "fr", "2.1. d'abord ceci;"), (3, "nl", "2.2. dan dat."), (3, "fr", "2.2. puis cela.")]
    REPORT = [(1, "nl", "VERSLAG"), (3, "nl", "I. — PROCEDURE"), (3, "fr", "I. — PROCÉDURE"), (3, "nl", "Basistekst voor de bespreking"), (3, "nl", "De Kamer van volksvertegenwoordigers,"),
              (3, "fr", "La Chambre des représentants,")]
    DISCUSSION = [(4, "nl", "II. — ALGEMENE BESPREKING"), (4, "fr", "II. — DISCUSSION GÉNÉRALE"), (4, "nl", "Een lid spreekt."), (5, "nl", "III. — STEMMINGEN")]

    def test_a_report_is_read_by_its_recitals_and_requests(self):  # 56K0742001, 56K1232001, 56K1315001, 56K1514001
        rows = [*self.REPORT, *self.RECITALS, *self.REQUESTS, *self.DISCUSSION]
        end = len(rows) - len(self.DISCUSSION) - 1
        row = self.verdict(rows, stage=(6, end), main=True, label="VERSLAG - KAMER")
        self.assertEqual((row.verdict, row.methods[1]["name"], row.methods[1]["answer"]["to_index"]), (AGREE, rules.REQUESTS, end), row.summary)
        self.assertNotIn("last_paragraph_rests_on", row.detail)
        # A version that runs on to the end of the report is seen now.
        self.assertEqual(self.verdict(rows, stage=(6, len(rows) - 1), main=True, label="VERSLAG - KAMER").verdict, DISAGREE)

    def test_the_run_of_recitals_and_requests(self):
        text = [*self.RECITALS, *self.REQUESTS]
        small = [(4, "nl", "II. — Algemene bespreking"), *self.DISCUSSION[2:]]
        numbered = [*self.RECITALS[:2], (3, "nl", "1. een punt;"), (3, "nl", "2. nog een;"), (3, "nl", "3. en nog een;"), *self.RECITALS[2:], *self.REQUESTS]  # the points of recital A
        for name, rows, behind in (("capitals", text, self.DISCUSSION), ("small letters", text, small), ("points in a recital", numbered, self.DISCUSSION)):
            with self.subTest(name):
                found = bounds.by_requests(blocks(*self.REPORT, *rows, *behind))
                self.assertEqual((found.start, found.end), (6, 5 + len(rows)))
        long = [(4, "nl", f"Een lid zegt {n}.") for n in range(bounds.SECTION_WITHIN + 1)]
        for name, rows in (("no section", text), ("no requests", [*self.RECITALS, *self.DISCUSSION]), ("a later section", [*text, *long, self.DISCUSSION[-1]])):
            with self.subTest(name), self.assertRaises(NoAnswer):
                bounds.by_requests(blocks(*self.REPORT, *rows))
        self.assertEqual([bounds._next_letter(x) for x in ("A", "Y", "Z", "AA", "ZZ")], ["B", "Z", "AA", "BB", "AAA"])

    def test_tables_need_a_second_mark(self):
        text = [*COVER, *articles(5)]
        def tables(heading, rows, extra=()):
            return bounds.annex_marks(blocks(*text, (7, "nl", heading), *[(7, "und", f"post {n} 100 200 300") for n in range(rows)], *extra), None).get("figures")
        article = (8, "nl", "Art. 4")
        self.assertEqual(tables("Overzicht", 300), len(text))
        self.assertIsNone(tables("Overzicht", 300, [article]))  # articles go on behind the figures
        self.assertIsNone(tables("Overzicht", 30))
        self.assertEqual(tables("TABEL 1", 30), len(text))  # a small set below the heading of a table
        self.assertIsNone(tables("TABEL 1", 5))

    def test_the_title_of_a_budget_is_no_division(self):
        for title, first in (("Eerste aanpassing van de Middelenbegroting", False), ("eerste aanpassing", False), ("Premier ajustement du budget", False), ("EERSTE DEEL", True), ("PREMIÈRE PARTIE", True),
                             ("HOOFDSTUK 1", True), ("TITRE PREMIER", True), ("CHAPITRE UN", True), ("Eerste boek", True)):
            with self.subTest(title):
                self.assertEqual(bounds._FIRST.match(title) is not None, first)

    def test_a_second_text_behind_the_names(self):  # 56K1634001 without the heading of its explanatory text
        first = [*COVER, *TITLE, *articles(5), (6, "nl", "8 juni 2026"), (6, "fr", "8 juin 2026")]
        second = [(8, "nl", "VOORSTEL"), (8, "fr", "PROPOSITION"), *articles(8), (9, "nl", "8 juni 2026"), (9, "fr", "8 juin 2026"), (9, "und", "Ann Example (PS)")]
        found = bounds.by_article_run(blocks(*first, (6, "und", "Ann Example (PS)"), *second))
        self.assertEqual((found.start, found.end), (5, len(first) - 3))
        # No names under the date: a memorandum quotes an act, and the text comes behind it (56K0272001).
        found = bounds.by_article_run(blocks(*first, *second))
        self.assertGreater(found.start, len(first))

    def test_one_language_without_a_closed_run(self):  # 56K1378037, 56K1751001
        rows = [*COVER, *TITLE, *articles(5), (6, "nl", "Gegeven te Brussel, 18 mei 2026"), (6, "nl", "FILIP")]
        row = self.verdict(rows, stage=(5, len(rows) - 3), main=True)
        self.assertEqual((row.verdict, list(row.detail["ends_by_language"])), (AGREE, ["nl"]), row.summary)
        self.assertIn("not compared in that language", row.summary)

    def test_a_paragraph_that_closes_another_text(self):
        long = "Deze wet treedt in werking op de eerste dag van de maand na die waarin zij is bekendgemaakt in het Belgisch Staatsblad."
        here = blocks((3, "nl", "Een zin."), (3, "nl", long))
        front = [(1, "nl", "WETSONTWERP"), (2, "nl", "Afkortingen bij de nummering van de publicaties")]
        half = long.index("maand")
        for rows, ends, closed in (([(3, "nl", long)], 1, "end"), ([(3, "nl", long), (3, "nl", "Er volgt meer tekst.")], 1, "heading"), ([(3, "nl", long), (3, "und", "12")], 1, "end"), ([(3, "nl", long), (3, "fr", "Une phrase."), (3, "und", "18 mei 2026"), (3, "und", "18 mai 2026")], 2, "line"),
                           ([(3, "nl", long[:half]), (3, "fr", "Une phrase."), (3, "nl", long[half:])], 3, "end"), ([(3, "nl", f"{long} {'En nog veel andere woorden die hier niet staan. ' * 4}")], 1, ""),
                                   ([(3, "nl", f"{'Heel andere woorden die hier niet staan. ' * 4} {long[-40:]}")], 1, ""), ([(3, "fr", long)], 1, "")):
            with self.subTest(rows):
                self.assertEqual(bounds.ends_alike(here, 1, blocks(*front, *rows), (2, 1 + ends)), closed)
        self.assertEqual(bounds.ends_alike(here, 1, blocks(*front, (3, "nl", long), (3, "nl", "Nog een lange zin die tot de tekst hoort.")), (2, 3)), "")

    def test_a_jump_in_the_printed_numbering(self):  # 56K1536001
        prose = [(5, language, f"{word} {n} " + " ".join(f"{word}{n}x{k}" for k in range(9)) + ".") for n in range(31) for language, word in (("nl", "lid"), ("fr", "alinéa"))]
        own = [(6, "nl", "Art. 6"), (6, "fr", "Art. 6"), (6, "nl", "Deze wet treedt in werking op een datum die de Koning bepaalt."), (6, "fr", "La présente loi entre en vigueur à une date fixée par le Roi.")]
        rows = [*COVER, *TITLE, *articles(5, (1, 2)), *prose, *article(6, 5, 1), *own, *CLOSING]  # too far from the closing line
        with self.assertRaisesRegex(bounds.NumberingJump, "from article 2 to article 5"):
            bounds.by_article_run(blocks(*rows))
        with self.assertRaises(NoAnswer) as no_jump:
            bounds.by_article_run(blocks(*[r for r in rows if r not in article(6, 5, 1)]))  # one higher number is no numbering
        self.assertNotIsInstance(no_jump.exception, bounds.NumberingJump)
        wrong = [(5, "fr", "Art. 3"), *[(p, "fr", t) for p, _, t in article(6, 4, 1)]]  # printed, and read in the other language (56K1202001)
        with self.assertRaises(NoAnswer) as no_jump:
            bounds.by_article_run(blocks(*rows[:len(rows) - 12], *wrong, *rows[len(rows) - 12:-4]))
        self.assertNotIsInstance(no_jump.exception, bounds.NumberingJump)
        row = self.verdict(rows, ("004", [*COVER, *articles(5, (1, 2)), *prose, *article(6, 5, 1), (6, "nl", "Art. 6"), (6, "fr", "Art. 6"), (6, "nl", "Een heel andere slotbepaling, die niemand kende."), (6, "fr", "Une disposition finale tout autre, inconnue jusqu'ici.")]), stage=(5, len(rows) - 5), main=True)
        self.assertEqual((row.verdict, row.detail.get("reason_class")), (UNANSWERED, "numbering-jump"), row.summary)

    def test_the_annex_is_taken_off_for_both_ways(self):
        text = [*COVER, *articles(5)]
        rows = [*text, *table(7, 1)]
        row = self.verdict(rows, ("001", MAIN), stage=(3, len(text) - 1), bill=Bill(blocks(*MAIN)))
        self.assertEqual(row.verdict, AGREE, row.summary)
        for method in row.methods[1:3]:
            self.assertEqual(method["answer"]["annex_from"], blocks(*rows)[len(text)].anchor)
            self.assertIn("where the annex behind the text starts", method["shares"])
