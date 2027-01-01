"""The second and third ways of each extraction step (pure), and the command that runs them over stored data.

Every document is built here: nothing is fetched and no official PDF is used.
"""
import csv
import io
import re
from datetime import date
from html import unescape
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from crosscheck import bounds, counts, facts, outcome, pdfwords, runner, sheets
from crosscheck.rules import bounds as bounds_rules
from crosscheck.rules import counts as counts_rules
from crosscheck.bounds import NoAnswer, Span
from crosscheck.models import AGREE, BROKEN, DISAGREE, HOLDS, TOLERANCE, UNANSWERED, CrossCheck
from legislation.models import ChangeSummary, TextStage
from legislation.stagefinder import find_in_main
from sources import archive
from sources.models import Document

from .crosscheck_builder import ARTICLES, adopted_text, amendment_sheet, government_bill, government_page
from .pdf_builder import pdf
from .test_bulkamendments import BulkAmendmentBase
from .test_stagefinder import blocks, pointer_pdf

FIRST, ARTICLE_RUN, WORDING, BOOKMARKS = bounds_rules.FIRST_WAY, "run of numbered articles", "wording shared with another document", "bookmarks of the PDF"


def unloadable_page() -> bytes:
    """A file of two pages whose second entry in the list of pages is no page (it is the font): PDFium opens the file and
    cannot load that page; pdfminer, behind the stored text, passes over it."""
    raw = pdf([[(50, 100, "eerste bladzijde")], [(50, 100, "tweede bladzijde")]])
    kids = re.search(rb"/Kids \[(\d+) 0 R (\d+) 0 R\]", raw)
    bad = raw.replace(kids.group(0), b"/Kids [%s 0 R 3 0 R]" % kids.group(1) + b" " * (len(kids.group(2)) - 1))
    assert len(bad) == len(raw)  # the table of offsets still holds
    return bad


def text_rows(page, second="Het plafond bedoeld in artikel 12 van de wet van 3 juli 1978 wordt verhoogd tot duizend euro per jaar."):
    """The rows of a text of three articles under the heading of a first chapter, Dutch and French paragraph by paragraph."""
    return [(page, "nl", "HOOFDSTUK 1"), (page, "fr", "CHAPITRE 1er"), (page, "nl", "Algemene bepaling"), (page, "fr", "Disposition générale"),
            (page, "nl", "Artikel 1"), (page, "fr", "Article 1er"),
            (page, "nl", "Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet."),
            (page, "fr", "La présente loi règle une matière visée à l'article 74 de la Constitution."),
            (page, "nl", "Art. 2"), (page, "fr", "Art. 2"), (page, "nl", second),
            (page, "fr", "Le plafond visé à l'article 12 de la loi du 3 juillet 1978 est porté à mille euros par an."),
            (page, "nl", "Art. 3"), (page, "fr", "Art. 3"),
            (page, "nl", "Deze wet treedt in werking de dag waarop ze in het Belgisch Staatsblad wordt bekendgemaakt."),
            (page, "fr", "La présente loi entre en vigueur le jour de sa publication au Moniteur belge.")]


def hefboom():
    """A main document laid out like 56K1550001: "HOOFDSTUK 1" stands in the memorandum, in the preliminary draft and
    in the bill, and the bill is the last of the three. Returns (blocks, index of the bill's chapter heading, index of
    its article 1, index of its last paragraph)."""
    rows = [(1, "nl", "WETSONTWERP"), (1, "fr", "PROJET DE LOI"), (2, "nl", "Afkortingen bij de nummering van de publicaties"),
            (3, "nl", "MEMORIE VAN TOELICHTING"), (3, "nl", "HOOFDSTUK 1"), (3, "nl", "Algemene bepaling"), (3, "nl", "Artikel 1"),
            (3, "nl", "Dit artikel behoeft geen bijzondere commentaar."), (3, "nl", "Art. 2"),
            (3, "nl", "Dit artikel verhoogt het plafond om de hoger uiteengezette redenen."),
            (4, "nl", "VOORONTWERP VAN WET"), (4, "fr", "AVANT-PROJET DE LOI"),
            *text_rows(4, second="Het plafond bedoeld in artikel 12 van de wet van 3 juli 1978 wordt verhoogd tot negenhonderd euro."),
            (5, "nl", "ADVIES VAN DE RAAD VAN STATE"),
            *[(5, "nl", f"De Raad van State merkt over punt {n} op dat de onderzochte bepaling een nauwkeuriger verantwoording vergt dan de memorie geeft.") for n in range(1, 9)],
            (6, "nl", "WETSONTWERP"), (6, "fr", "PROJET DE LOI"), (6, "nl", "FILIP,"), (6, "nl", "Koning der Belgen,"),
            (6, "nl", "Aan allen die nu zijn en hierna wezen zullen, Onze Groet.")]
    chapter = len(rows)
    rows += text_rows(6)
    last = len(rows) - 1
    rows += [(7, "nl", "Gegeven te Brussel, 18 mei 2026"), (7, "fr", "Donné à Bruxelles, le 18 mai 2026"), (7, "und", "FILIP"),
             (8, "nl", "COÖRDINATIE VAN DE ARTIKELEN"), (8, "nl", "Artikel 12 van de wet van 3 juli 1978 zoals het zou luiden.")]
    return blocks(*rows), chapter, chapter + 4, last


class ArticleRunTests(SimpleTestCase):
    def test_the_bill_is_the_last_run_of_articles_that_a_dating_line_closes(self):
        bl, chapter, article_1, last = hefboom()
        self.assertEqual([b.text for b in bl].count("HOOFDSTUK 1"), 3)
        self.assertEqual(bounds.by_article_run(bl), Span(chapter, last))
        # The first way starts at the heading of the chapter too, and ends at the same paragraph.
        found = find_in_main(bl, "WETSONTWERP - KAMER")
        self.assertEqual((found.from_anchor, found.to_anchor), (bl[chapter].anchor, bl[last].anchor))
        self.assertEqual(article_1 - chapter, 4)
        runs = bounds.article_runs(bl, "nl")
        self.assertEqual([(r.at[1], r.closed_at is not None) for r in runs], [(2, False), (3, False), (3, True)])  # memorandum, draft, bill

    def test_a_sentence_about_another_act_or_an_inserted_article_is_no_heading(self):
        for text, number in (("Artikel 1", 1), ("Article 1er", 1), ("Art. 12.", 12), ("Art. 3 De Koning bepaalt de regels.", 3), ("Enig artikel", 1), ("Article unique", 1),
                             ("Artikel 12 van dezelfde wet wordt opgeheven.", None), ("Art. 2/1", None), ("Art. 2bis", None), ("De artikelen 3 en 4 treden in werking.", None)):
            with self.subTest(text=text):
                self.assertEqual(bounds.article_number(text), number)

    def test_heading_on_a_line_of_its_own_inside_a_block_and_dating_line_run_into_the_last_article(self):
        bl = blocks((3, "nl", "HOOFDSTUK I\nAlgemene bepaling\nArtikel 1\nDeze wet regelt een aangelegenheid."), (3, "nl", "Art. 2\nHet contingent is 27.500."),
                    (3, "nl", "Art. 3\nDeze wet treedt in werking de dag van haar bekendmaking. Gegeven te Brussel, 12 november 2024"), (3, "und", "FILIP"))
        self.assertEqual(bounds.by_article_run(bl), Span(0, 2))  # the dating line is inside the last block, which is then the last block

    def test_a_date_in_a_sentence_or_in_a_table_of_an_annex_closes_nothing(self):
        bl = blocks((3, "nl", "Artikel 1"), (3, "nl", "Deze wet treedt in werking op 1 januari 2026."), (4, "und", "1 December 2023"))
        with self.assertRaisesMessage(NoAnswer, "closed by a dating line"):
            bounds.by_article_run(bl)

    def test_without_an_article_1_there_is_no_answer(self):
        with self.assertRaisesMessage(NoAnswer, "heading of an article 1"):
            bounds.by_article_run(blocks((3, "nl", "De Kamer vraagt de regering het plan uit te voeren."), (3, "nl", "3 april 2026")))

    def test_an_adopted_text_without_a_dating_line_ends_with_the_document_but_for_stray_last_blocks(self):
        bl = blocks((3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze wet regelt een aangelegenheid."), (3, "fr", "La présente loi règle une matière."),
                    (3, "und", "12"))
        self.assertEqual(bounds.by_article_run(bl, needs_closing=False), Span(0, 3))
        with self.assertRaises(NoAnswer):
            bounds.by_article_run(bl)

    def test_a_run_closed_in_one_language_outweighs_an_open_run_in_the_other(self):
        # Found on 56K1378037: one French heading was not read, the French run stayed open and ran on to the end of the annexes.
        bl = blocks((3, "nl", "Artikel 1"), (3, "fr", "Article 1er"), (3, "nl", "Deze wet regelt een aangelegenheid."), (3, "fr", "La présente loi règle une matière."),
                    (3, "nl", "Art. 2"), (3, "fr", "Art 2 mal imprimé"), (3, "nl", "Zij treedt in werking."), (3, "fr", "Elle entre en vigueur."),
                    (3, "nl", "Brussel, 13 mei 2026."), (4, "und", "BIJLAGE 1"), (4, "nl", "Een tabel met bedragen die bij de wet hoort."))
        self.assertEqual(bounds.by_article_run(bl, needs_closing=False), Span(0, 7))

    def test_runs_of_the_two_languages_in_different_parts_are_refused(self):
        bl = blocks((3, "nl", "Artikel 1"), (3, "nl", "Deze wet regelt iets."), (3, "nl", "3 april 2026"),
                    (9, "fr", "Article 1er"), (9, "fr", "La loi règle une matière."), (9, "fr", "3 avril 2026"))
        with self.assertRaisesMessage(NoAnswer, "same part"):
            bounds.by_article_run(bl)


class AlignmentTests(SimpleTestCase):
    def test_the_bill_is_the_part_whose_paragraphs_the_adopted_text_prints_not_the_draft_before_it(self):
        bl, chapter, _, last = hefboom()
        adopted = blocks((1, "nl", "Tekst aangenomen door de commissie"), *text_rows(3))
        self.assertEqual(bounds.by_alignment(bl, adopted).span, Span(chapter, last))

    def test_it_ends_where_the_two_documents_stop_saying_the_same(self):
        bl, chapter, _, last = hefboom()
        amended = text_rows(3)[:-2] + [(3, "nl", "De Koning bepaalt de datum waarop elk van de artikelen uitwerking heeft."),
                                       (3, "fr", "Le Roi fixe la date à laquelle chacun des articles produit ses effets.")]
        self.assertEqual(bounds.by_alignment(bl, blocks(*amended)).span, Span(chapter, last - 2))  # shorter, by the reworded last article

    def test_a_text_printed_twice_under_a_heading_of_its_own_is_two_runs_and_the_later_one_is_the_text(self):
        def copy(page):
            rows = []
            for n in range(1, 31):
                rows += [(page, "nl", "Artikel 1" if n == 1 else f"Art. {n}"),
                         (page, "nl", f"In artikel {100 + n} van de wet van 3 juli 1978 wordt het bedrag {n * 7} vervangen door het bedrag {n * 9}.")]
            return rows
        front = [(1, "nl", "WETSONTWERP"), (2, "nl", "Afkorting bij de nummering van de publicaties")]
        heading = [(6, "nl", "WETSONTWERP"), (6, "fr", "PROJET DE LOI")]
        bl = blocks(*front, *copy(3), *heading, *copy(6))
        self.assertEqual(bounds.by_alignment(bl, blocks(*front, *copy(3))).span, Span(2 + 60 + 2, 2 + 60 + 2 + 59))

    def test_no_shared_wording_is_no_answer(self):
        bl, *_ = hefboom()
        with self.assertRaisesMessage(NoAnswer, "shares enough wording"):
            bounds.by_alignment(bl, blocks((3, "nl", "Een heel andere tekst over visserij en landbouw in de Noordzee, zonder enig verband.")))
        with self.assertRaisesMessage(NoAnswer, "first pages"):
            bounds.by_alignment(bl, blocks((1, "nl", "Tekst aangenomen"), (2, "nl", "Afkorting bij de nummering van de publicaties")))


class BookmarkTests(SimpleTestCase):
    MARKS = [("56K1550001(W1550_MEM)", 2), ("56K1550001(W1550_AVP)", 53), ("56K1550001(W1550_RVS)", 80), ("56K1550001(W1550_PRJ)", 95), ("56K1550001(W1550_COR)", 123)]

    def test_the_part_marked_as_the_bill_runs_to_the_page_before_the_next_part(self):
        self.assertEqual(bounds.bill_pages(self.MARKS, 268), (96, 123))
        self.assertEqual(bounds.bill_pages(self.MARKS[:4], 130), (96, 130))  # the last part runs to the end of the file
        self.assertEqual(bounds.bill_pages([("doc(W1_PJL)", 4), ("doc(W1_PJL_ANNEXE)", 9)], 20), (5, 9))  # an annex has a bookmark of its own

    def test_no_bookmarks_none_for_the_bill_or_two_bills_are_no_answer(self):
        for marks, message in (([], "has no bookmarks"), (self.MARKS[:3], "marks the bill"), ([*self.MARKS, ("56K1550001(W1551_PRJ)", 200)], "2 bookmarks")):
            with self.subTest(message=message), self.assertRaisesMessage(NoAnswer, message):
                bounds.bill_pages(marks, 268)

    def test_bookmarks_are_read_from_a_file_with_the_second_reader(self):
        raw = pdf([[(50, 100, "een")], [(50, 100, "twee")], [(50, 100, "drie")]], bookmarks=[("56K0007001(W0007_MEM)", 0), ("56K0007001(W0007_PRJ)", 1)])
        marks, page_count = bounds.read_bookmarks(raw)
        self.assertEqual((marks, page_count), ([("56K0007001(W0007_MEM)", 0), ("56K0007001(W0007_PRJ)", 1)], 3))
        self.assertEqual(bounds.bill_pages(marks, page_count), (2, 3))
        self.assertEqual(bounds.read_bookmarks(pdf([[(50, 100, "een")]])), ([], 1))


class SecondReaderTests(SimpleTestCase):
    def test_same_page_read_twice_agrees_whatever_the_spaces_and_hyphens(self):
        page = pdfwords.compare_page(["Deze wet regelt een aangelegen-", "heid bedoeld in artikel 74."], "Deze wet regelt een aangelegenheid\r\nbedoeld in artikel 74.")
        self.assertEqual((page.only_stored, page.only_second, page.lines, page.apart), (0, 0, 2, 0))

    def test_lost_text_two_columns_read_as_one_line_and_text_read_backwards_are_told_apart(self):
        lost = pdfwords.compare_page(["Deze wet regelt een aangelegenheid."], "Deze wet regelt een aangelegenheid.\nEen regel die alleen de tweede lezer geeft.")
        self.assertEqual((lost.only_stored, lost.only_second > 30, lost.apart), (0, True, 0))
        merged = pdfwords.compare_page(["4. neemt zich voor het reglement 4. s'engage à donner force de loi"], "4. s'engage à donner force de loi\n4. neemt zich voor het reglement")
        self.assertEqual((merged.only_stored, merged.only_second, merged.lines, merged.apart, merged.backwards), (0, 0, 1, 1, 0))  # same characters, another line
        mirrored = pdfwords.compare_page(["NETSGNAVTNO ED NAV LAATOT"], "TOTAAL VAN DE ONTVANGSTEN")
        self.assertEqual((mirrored.only_stored, mirrored.apart, mirrored.backwards), (0, 1, 1))

    def test_header_lines_are_compared_on_characters_only_and_font_codes_are_counted(self):
        page = pdfwords.compare_page(["Deze wet regelt een aangelegenheid."], "DOC 56 0168/005 3\nDeze wet regelt een aangelegenheid.", characters_only=["DOC 56 0168/005 33"])
        self.assertEqual((page.only_stored, page.only_second, page.lines, page.apart), (1, 0, 1, 0))  # the page number the first reader gives twice
        coded = pdfwords.compare_page(["(cid:90)(cid:47)(cid:4)(cid:3)", "gewone tekst van de bladzijde"], "gewone tekst van de bladzijde")
        self.assertEqual((coded.coded, coded.apart, coded.only_stored), (1, 0, 0))  # the font codes are no letters: left out of the counts
        self.assertEqual(pdfwords.compare_page(["kort"], "iets anders").lines, 0)  # a short line could stand anywhere by chance

    def test_second_reader_reads_a_built_file_and_refuses_what_is_no_pdf(self):
        self.assertEqual([text.strip() for text in pdfwords.read_pages(pdf([[(50, 100, "eerste bladzijde")], [(50, 100, "tweede bladzijde")]]))],
                         ["eerste bladzijde", "tweede bladzijde"])
        with self.assertRaisesMessage(pdfwords.SecondReadError, "cannot open"):
            pdfwords.read_pages(b"this is not a PDF file")

    def test_a_page_the_second_reader_cannot_load_is_a_refusal_that_names_the_page(self):
        bad = unloadable_page()
        self.assertEqual(bounds.read_bookmarks(bad), ([], 2))  # the file opens
        with self.assertRaisesMessage(pdfwords.SecondReadError, "PDFium cannot read page 2 of 2: Failed to load page"):
            pdfwords.read_pages(bad)

    def test_the_order_of_lines_on_a_page_is_not_compared_and_the_page_says_so(self):
        lines = ["line number three is here", "line number one is here", "line number two is here"]
        page = pdfwords.compare_page(lines, "line number one is here\nline number two is here\nline number three is here")
        self.assertEqual((page.only_stored, page.only_second, page.lines, page.apart), (0, 0, 3, 0))  # shuffled lines pass: a stated limit
        from crosscheck.about import ABOUT

        self.assertIn("The order of the lines and blocks of a page is not compared", ABOUT["pdf-text"]["shares"])


class CountTests(SimpleTestCase):
    A, B, C = ("De Koning bepaalt de nadere regels van het toezicht door de bevoegde dienst.", "Het plafond wordt verhoogd tot duizend euro per jaar.",
               "Deze wet treedt in werking de dag van haar bekendmaking in het Belgisch Staatsblad.")

    def count(self, left, right):
        return tuple(counts.count(left, right)[key] for key in counts_rules.COUNT_KEYS)

    def test_moved_reworded_removed_and_added(self):
        self.assertEqual(self.count([self.A, self.B, self.C], [self.C, self.A, self.B]), (2, 0, 1, 0, 0))
        reworded = self.B.replace("duizend", "negenhonderd")
        self.assertEqual(self.count([self.A, self.B, self.C], [self.A, reworded, "Een geheel nieuw artikel over iets anders dat nergens op lijkt."]), (1, 1, 0, 1, 1))
        self.assertEqual(self.count(["Een zin.", "Een zin."], ["Een zin."]), (1, 0, 0, 1, 0))  # counted as often as printed
        self.assertEqual(self.count([], [self.A]), (0, 0, 0, 0, 1))

    def test_hyphens_spaces_capitals_and_quotation_marks_make_no_change_but_a_word_does(self):
        self.assertEqual(self.count(["de geplande inspannin-gen om het “quotum” te halen"], ["De geplande inspannin\u00ad gen om het \"quotum\" te halen"]), (1, 0, 0, 0, 0))
        self.assertEqual(self.count(["Het bedrag is 100 euro."], ["Het bedrag is 200 euro."]), (0, 1, 0, 0, 0))
        self.assertEqual(self.count(["artikelen 10-12"], ["artikelen 1012"]), (0, 0, 0, 1, 1))

    def test_note_names_the_partner(self):
        earlier = ["Art. 2 De minister beslist.", "Art. 3 Het hof doet uitspraak."]
        self.assertEqual(self.count(earlier, ["Art. 2 (nieuw) De minister beslist.", "Art. 4 (anciens art. 3 et 5) Beroep staat open."]), (0, 1, 0, 1, 1))
        self.assertEqual(counts.heading("Art. 3 (vroeger\u00a0art. 2) Tekst."), (("article", "3"), ("article", "2"), "Tekst"))
        self.assertIsNone(counts.heading("Art. 1\u00b9 De"))
        self.assertEqual(counts.heading("HOOFDSTUK IIbis (VROEGER HOOFDSTUK II) Slot"), (("chapter", "2bis"), ("chapter", "2"), "Slot"))
        for text in ("Artikel 12 van dezelfde wet", "Titel 3 van het Wetboek", "Hoofdstuk 4, afdeling 2, en", "art. 3 Tekst", "Artikelen 3 en 4"):
            with self.subTest(text=text):
                self.assertIsNone(counts.heading(text))

    def test_paragraphs_are_cut_from_the_stored_lines(self):
        blocks = [("a", "", "HOOFDSTUK 1\nAlgemene bepaling\nArtikel 1\nDeze wet regelt een\nzaak van de"), ("b", "", "overheid."), ("c", "", "Art. 2 (nieuw)"), ("d", "", "Zie, bedoeld in\nArtikel 8,\nvan de wet.")]
        self.assertEqual(counts.paragraphs(blocks), ["HOOFDSTUK 1 Algemene bepaling", "Artikel 1 Deze wet regelt een zaak van de overheid.", "Art. 2 (nieuw) Zie, bedoeld in Artikel 8, van de wet."])

    def test_the_two_ways_agree_on_random_texts(self):
        """The two procedures for the longest common sequence of words, for the pairing in order and for what has moved."""
        import random

        from legislation import diffing

        draw = random.Random(3)
        for _ in range(1000):
            one, two = (draw.choices("abcd", k=draw.randint(0, 12)) for _ in range(2))
            self.assertEqual(counts.common(one, two), diffing.common_words(diffing._masks(tuple(one)), len(one), tuple(two)), (one, two))
        vocabulary, moved = ("aan", "bij", "cent", "dan", "een"), 0
        for _ in range(1000):
            left, right = ([" ".join(draw.choices(vocabulary, k=draw.randint(1, 5))) for _ in range(draw.randint(0, 9))] for _ in range(2))
            first, second = diffing.compare([("", t) for t in left], [("", t) for t in right]).counts, counts.count(left, right)
            self.assertEqual((first["equal"], first["changed"]), (second["unchanged"], second["reworded"]), (left, right))
            moved += first["moved"] != second["moved"]
        self.assertLessEqual(moved, 5)  # where several pairings in order are equally good, what is left over can differ


class FactTests(SimpleTestCase):
    def test_dates_printed_in_dutch_and_french(self):
        self.assertEqual(facts.printed_date("19 mei 2026"), ("nl", date(2026, 5, 19)))
        self.assertEqual(facts.printed_date("1er  août 2025"), ("fr", date(2025, 8, 1)))
        for line in ("Brussel, 19 mei 2026", "31 februari 2026", "19 May 2026", "mei 2026"):
            self.assertIsNone(facts.printed_date(line), line)

    def test_cover_gives_every_number_and_date_it_prints(self):
        cover = facts.cover_facts(["DOC 56 1550/001 1"], ["WETSONTWERP", "19 mei 2026", "19 mai 2026", "houdende de uitvoering van het hefboomplan"])
        self.assertEqual(cover, {"numbers": [(56, 1550, "001")], "dates": {"nl": [date(2026, 5, 19)], "fr": [date(2026, 5, 19)]}, "replaces": []})
        two = facts.cover_facts(["DOC 56 1550/008 1550/007"], ["9 juli 2026", "10 juli 2026"])
        self.assertEqual((len(two["numbers"]), len(two["dates"]["nl"])), (2, 2))  # the caller refuses a page that prints two

    def test_number_in_the_properties_of_the_file(self):
        self.assertEqual(facts.keyword_number("56k1550001"), (56, 1550, "001"))
        for keywords in ("", "wetsontwerp", "56k1550001 56k1550002"):
            self.assertIsNone(facts.keyword_number(keywords), keywords)
        self.assertEqual(facts.read_keywords(pdf([[(50, 100, "een")]], keywords="56k0007001")), "56k0007001")
        self.assertEqual(facts.read_keywords(pdf([[(50, 100, "een")]])), "")

    def test_rules_a_dossier_page_must_satisfy(self):
        def doc(number, filed, distributed=None, adopted=False):
            return {"number": number, "filed_on": filed, "distributed_on": distributed, "adopted_text": adopted}
        fine = facts.page_rules(submitted_on=date(2025, 1, 10), status_labels=["AANGENOMEN KAMER"], law_dated_on=date(2025, 6, 1), gazette_published_on=date(2025, 6, 20),
                                documents=[doc("001", date(2025, 1, 10), date(2025, 1, 12)), doc("002", date(2025, 3, 1), adopted=True)])
        self.assertEqual([r["holds"] for r in fine], [True] * 5)
        broken = facts.page_rules(submitted_on=date(2025, 1, 10), status_labels=["AANGENOMEN KAMER"], law_dated_on=date(2025, 6, 1), gazette_published_on=date(2025, 5, 20),
                                  documents=[doc("001", date(2025, 1, 9), date(2025, 1, 2)), doc("005", date(2028, 12, 18))])
        self.assertEqual([r["holds"] for r in broken], [False] * 5)
        self.assertIn("not listed: 002, 003, 004", broken[0]["detail"])
        self.assertIn("document 001 filed 2025-01-09, submission 2025-01-10", broken[1]["detail"])
        empty = facts.page_rules(submitted_on=None, status_labels=[], law_dated_on=None, gazette_published_on=None, documents=[])
        self.assertEqual([r["holds"] for r in empty], [None] * 5)  # a rule whose values the page does not print is not tested: it does not hold
        self.assertEqual([r["detail"] for r in empty], [
            "the page lists no document of the Chamber", "the page prints no submission date", "no document has both a filing date and a distribution date",
            "the status printed is not “adopted in the Chamber”", "the page prints no date of the law"])
        part = facts.page_rules(submitted_on=date(2025, 1, 10), status_labels=["IN BEHANDELING KAMER"], law_dated_on=date(2025, 6, 1), gazette_published_on=None,
                                documents=[doc("001", None)])
        self.assertEqual([(r["holds"], r["detail"]) for r in part], [
            (True, ""), (None, "no document has a filing date"), (None, "no document has both a filing date and a distribution date"),
            (None, "the status printed is not “adopted in the Chamber”"), (None, "the page prints no date of publication")])


class SheetTests(SimpleTestCase):
    def test_headings_are_counted_per_language_and_a_decree_number_is_none(self):
        found = sheets.heading_numbers(["Nr. 1 van de heer Tester\r\nArt. 3\r\nN° 1 de M. Tester\r\nnr. 38 van 27 juli 1967 houdende inrichting van het sociaal statuut",
                                        "Nr. 2 van de dames Schlitz en De Sutter\r\nNr° 2 de Mmes Schlitz et De Sutter\r\nN 3 de M. Boukili\r\nNr. 3 van de heer Boukili"])
        self.assertEqual(found, {"nl": [1, 2, 3], "fr": [1, 2, 3]})


class Base(BulkAmendmentBase):
    def load(self, sheets_too=False, fiche_page=None, **bodies):
        s = self.site({7: fiche_page or government_page(7)}, **({"56K0007001": government_bill(), "56K0007004": adopted_text(), "56K0007005": pointer_pdf(),
                                                   "56K0007002": amendment_sheet()} | bodies))
        self.read_pages(s)
        self.texts(s)
        if sheets_too:
            self.sheets(s)
        call_command("build_change_summary", "56", stdout=StringIO())
        return s

    def check(self, *args) -> str:
        out = StringIO()
        call_command("cross_check", "56", *args, stdout=out)
        return out.getvalue()

    def row(self, kind, key):
        return CrossCheck.objects.get(kind=kind, key=key)

    def answers(self, check):
        return {m["name"]: m["answer"] for m in check.methods}


class CommandTests(Base):
    def test_every_step_is_answered_again_and_the_answers_are_stored_side_by_side(self):
        self.load(sheets_too=True)
        with mock.patch("sources.importer.fetch", side_effect=AssertionError("the cross-check asks the official site for nothing")):
            out = self.check()
        self.assertIn("version-bounds: 3 compared; all methods agree 2, within tolerance 0, disagree 0, not comparable 1", out)
        self.assertIn("pdf-text: 4 compared; all methods agree 4, within tolerance 0, disagree 0, not comparable 0", out)
        self.assertIn("document-facts: 4 compared; all methods agree 2, within tolerance 0, disagree 0, not comparable 2", out)
        self.assertIn("page-rules: 1 dossier page(s) against the rules (one source, no second method); no rule broken 1, a rule broken 0, no rule could be tested 0", out)
        self.assertNotIn("page-rules: 1 compared", out)
        rules = self.row("page-rules", "")
        # The page of the built dossier prints no law: one rule is not tested, and is not counted as holding.
        self.assertEqual((rules.verdict, rules.answered, rules.measure), (HOLDS, 4, 0))
        self.assertEqual(rules.summary, "No rule is broken: 4 of the 5 rules could be tested; 1 could not, because the page prints no values for it.")
        self.assertEqual([(m["answer"], m["reason"]) for m in rules.methods][-1], (None, "the page prints no date of publication"))  # not tested
        self.assertEqual(rules.methods[0]["answer"], {"holds": True, "detail": ""})
        self.assertIn("change-counts: 2 compared; all methods agree 2,", out)
        self.assertIn("amendment-numbers: 1 compared; all methods agree 1,", out, [(c.summary, c.methods) for c in CrossCheck.objects.filter(kind="amendment-numbers")])
        main = self.row("version-bounds", "001")
        answers = self.answers(main)
        # "HOOFDSTUK 1" stands on pages 3, 4 and 6: every way puts the bill on page 6, and the bookmarks agree.
        self.assertEqual([m["name"] for m in main.methods], [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS])
        self.assertEqual((answers[FIRST]["from_text"], answers[FIRST]["from_page"], answers[FIRST]["to_page"]), ("CHAPITRE 1er", 6, 7))
        self.assertEqual((answers[ARTICLE_RUN]["from_text"], answers[ARTICLE_RUN]["from_page"]), ("CHAPITRE 1er", 6))
        self.assertEqual((answers[WORDING]["from"], answers[WORDING]["to"], answers[WORDING]["aligned_with"]), (answers[FIRST]["from"], answers[FIRST]["to"], "document 004"))
        self.assertEqual(answers[BOOKMARKS], {"first_page": 6, "last_page": 7})
        self.assertEqual((main.verdict, main.measure, main.answered), (AGREE, 0, 4))
        self.assertEqual((main.detail["paragraph_methods"], main.detail["starts_apart"], main.detail["ends_apart"], main.detail["pages_only"]), (3, 0, 0, False))
        self.assertIn("3 methods give the same first and last paragraph.", main.summary)
        self.assertEqual(main.detail["against_first"][ARTICLE_RUN], [0, 0])
        self.assertTrue(all(m["version"] and m["shares"] for m in main.methods))
        stage = TextStage.objects.get(document__number="001")
        self.assertEqual((answers[FIRST]["from"], answers[FIRST]["to"]), (stage.from_anchor, stage.to_anchor))  # the first way is what the site shows
        pointer = self.row("version-bounds", "005")
        self.assertEqual((pointer.verdict, self.answers(pointer)[FIRST]), (UNANSWERED, {"same_as": "004"}))
        self.assertIn("its text is that of document 004", pointer.summary)
        facts_row = self.row("document-facts", "001")
        self.assertEqual((facts_row.verdict, [m["answer"] for m in facts_row.methods]),
                         (AGREE, [{"number": "56K0007/001", "date": "2023-11-24", "distributed": "2023-11-28"}, {"number": "56K0007/001", "date_nl": "2023-11-24", "date_fr": "2023-11-24"},
                                  {"number": "56K0007/001"}]))
        self.assertEqual(self.row("document-facts", "005").verdict, UNANSWERED)  # a file that prints neither in those places
        sheet = self.row("amendment-numbers", "002")
        self.assertEqual([m["answer"]["numbers"] for m in sheet.methods], [[1, 2], [1, 2], [1, 2]])  # "nr. 38 van 27 juli 1967" in the justification is no heading
        self.assertEqual(self.row("change-counts", "nl").detail["from"], "d001")

    def test_without_a_chapter_heading_all_methods_give_the_same_paragraphs(self):
        self.load(**{"56K0007001": government_bill(chapter=False), "56K0007004": adopted_text(chapter=False)})
        self.check("--check", "version-bounds")
        for number, methods in (("001", 4), ("004", 3)):
            with self.subTest(document=number):
                row = self.row("version-bounds", number)
                answers = self.answers(row)
                # No heading stands before article 1: the first way starts there too, as the run of articles does by construction.
                self.assertEqual({(a["from"], a["to"]) for name, a in answers.items() if name != BOOKMARKS}, {(answers[FIRST]["from"], answers[FIRST]["to"])})
                # The bookmark gives pages: it is not counted among the methods that give the same paragraphs.
                self.assertEqual((row.verdict, row.measure, row.answered, row.detail["paragraph_methods"]), (AGREE, 0, methods, 3))
                self.assertTrue(row.summary.startswith("3 methods give the same first and last paragraph."), row.summary)
                self.assertEqual("The PDF's bookmark puts the bill on pages 6 to 7: the text starts on the first of them and ends within them (pages, not paragraphs)."
                                 in row.summary, number == "001")

    def test_second_count_is_made_on_the_paragraphs_the_stored_count_was_made_on(self):
        """Work item 19b: the stored count divides a block at a heading printed inside it (diff-0.3). The second count
        must be made on the same paragraphs, or it reports counts that "do not add up" for every such comparison."""
        from legislation.models import ChangeSummary, TextBlock

        self.load()
        bill = TextStage.objects.get(document__number="001")
        anchor = next(a for a, text in bill.paragraphs("nl") if text == "Art. 2")
        TextBlock.objects.filter(doc_text__document=bill.document, anchor=anchor).update(text="HOOFDSTUK 2\nSlotbepaling\nArt. 2")
        ChangeSummary.objects.all().delete()
        call_command("build_change_summary", "56", stdout=StringIO())
        stored = ChangeSummary.objects.get(language="nl")
        self.assertEqual(stored.headings_cut, 2)
        self.check("--check", "change-counts")
        row = self.row("change-counts", "nl")
        self.assertEqual((row.verdict, row.measure), (AGREE, 0), row.summary)
        self.assertEqual((row.detail["paragraphs_earlier"], row.detail["paragraphs_later"]),
                         (stored.unchanged + stored.reworded + stored.removed, stored.unchanged + stored.reworded + stored.added))
        self.assertEqual(self.answers(row)[counts_rules.SECOND], {k: getattr(stored, k) for k in counts_rules.COUNT_KEYS})

    def test_text_that_one_way_loses_in_both_versions_is_a_disagreement_though_the_counts_are_the_same(self):
        from legislation import diffing

        self.load()
        real = diffing.normalise_paragraphs
        with mock.patch.object(diffing, "normalise_paragraphs", side_effect=lambda blocks: [(p[0], p[1][:-9]) for p in real(blocks)]):
            self.check("--check", "change-counts")
        row = self.row("change-counts", "nl")
        self.assertEqual((row.verdict, row.detail["apart"]), (DISAGREE, {}))
        self.assertIn("are cut otherwise by one of the two ways", row.summary)

    def test_counts_made_by_another_comparison_version_are_never_kept_as_the_answer(self):
        """Work item 19b brought a new comparison (diff-0.3). An answer stored about the counts of an older comparison
        is not shown as current: it goes when no count of the running code exists, and is computed again once
        `build_change_summary` has written the counts again."""
        self.load()
        self.check("--check", "change-counts")
        before = dict(CrossCheck.objects.filter(kind="change-counts").values_list("key", "input_digest"))
        self.assertEqual(sorted(before), ["fr", "nl"])
        with mock.patch("legislation.diffing.ENGINE_VERSION", "diff-9.9"):
            # the code is newer than the stored counts: there is nothing to answer about, and the old answers are removed
            self.assertIn("change-counts: 0 computed, 0 already current, 2 row(s) of vanished units removed", self.check("--check", "change-counts"))
            call_command("build_change_summary", "56", stdout=StringIO())
            self.assertIn("change-counts: 2 computed, 0 already current", self.check("--check", "change-counts"))
            row = self.row("change-counts", "nl")
            self.assertEqual((row.methods[0]["version"], row.verdict), ("diff-9.9", AGREE))
            self.assertNotEqual(row.input_digest, before["nl"])
            self.assertIn("change-counts: 0 computed, 2 already current", self.check("--check", "change-counts"))
        # and answers kept while the counts were written again are computed again, not left beside the new counts
        call_command("build_change_summary", "56", stdout=StringIO())
        self.assertIn("change-counts: 2 computed, 0 already current", self.check("--check", "change-counts"))
        self.assertEqual(self.row("change-counts", "nl").methods[0]["version"], ChangeSummary.objects.get(language="nl").engine_version)

    def test_run_is_idempotent_and_resumes_and_a_changed_input_is_computed_again(self):
        self.load()
        first = self.check()
        self.assertIn("version-bounds: 3 computed, 0 already current", first)
        made = dict(CrossCheck.objects.values_list("pk", "computed_at"))
        again = self.check()
        for kind in runner.CHECKS:
            self.assertIn(f"{kind}: 0 computed,", again)
        self.assertIn("version-bounds: 0 computed, 3 already current", again)
        self.assertEqual(dict(CrossCheck.objects.values_list("pk", "computed_at")), made)  # nothing was written
        self.assertEqual(again.split("stored for")[1], first.split("stored for")[1])
        # A run that stopped half way: the rows that are missing are made, the others are left.
        CrossCheck.objects.filter(kind="pdf-text", key="004").delete()
        self.assertIn("pdf-text: 1 computed, 2 already current", self.check("--check", "pdf-text"))
        # The dossier page is read again with another filing date: only what depends on it is computed again. The cover's
        # date (2025-04-04) is then 66 days before it, outside the window, and the stored page does not print that date.
        Document.objects.filter(code_raw="56K0007004").update(filed_on=date(2025, 6, 9))
        out = self.check()
        self.assertIn("document-facts: 1 computed, 2 already current", out)
        self.assertIn("page-rules: 1 computed, 0 already current", out)
        self.assertIn("version-bounds: 0 computed, 3 already current", out)
        changed = self.row("document-facts", "004")
        self.assertEqual((changed.verdict, changed.measure), (DISAGREE, 1))
        self.assertIn("The cover prints 2025-04-04, 66 days before the filing date", changed.summary)
        self.assertIn("the text search of the stored dossier page finds filing date 2025-04-04", changed.summary)

    def test_one_dossier_one_check_and_rows_of_vanished_units(self):
        self.load()
        out = self.check("--dossier", "56K0007", "--check", "page-rules", "--check", "document-facts")
        self.assertEqual(sorted(set(CrossCheck.objects.values_list("kind", flat=True))), ["document-facts", "page-rules"])
        self.assertNotIn("version-bounds: 0 computed", out.split("stored for")[0])
        self.check()
        stage = TextStage.objects.get(document__number="005")
        stage.delete()  # the versions were stored again and this one is gone: the count of changed paragraphs no longer exists
        from legislation.models import ChangeSummary

        ChangeSummary.objects.all().delete()
        partial = self.check("--dossier", "56K0007", "--check", "change-counts")
        self.assertIn("change-counts: 0 computed, 0 already current, 0 row(s) of vanished units removed", partial)  # a run for one dossier removes nothing
        self.assertEqual(CrossCheck.objects.filter(kind="change-counts").count(), 2)
        self.assertIn("change-counts: 0 computed, 0 already current, 2 row(s) of vanished units removed", self.check("--check", "change-counts"))
        self.assertEqual(CrossCheck.objects.filter(kind="change-counts").count(), 0)

    def test_what_makes_the_row_of_a_version_out_of_date(self):
        # Another document can confirm an end, so its version is an input; so is each method's version.
        self.load()
        self.check()
        self.assertIn("version-bounds: 0 computed", self.check("--check", "version-bounds"))
        number = CrossCheck.objects.filter(kind="version-bounds").count()
        stage = TextStage.objects.get(document__number="005")
        anchors = list(stage.document.text.blocks.filter(role="body").values_list("anchor", flat=True))
        TextStage.objects.filter(pk=stage.pk).update(to_anchor=next(a for a in anchors if a not in (stage.from_anchor, stage.to_anchor)))
        self.assertIn(f"version-bounds: {number} computed", self.check("--check", "version-bounds"))
        for name in ("ARTICLE_RUN", "REQUEST_RUN", "ALIGNMENT", "BOOKMARKS"):
            with self.subTest(name), mock.patch(f"crosscheck.bounds.{name}", "another"):
                self.assertIn(f"version-bounds: {number} computed", self.check("--check", "version-bounds"))

    def test_command_refuses_what_it_cannot_run_on(self):
        self.load()
        for args, message in ((("99",), "no dossier of legislature 99 is stored"), (("0",), "legislature must be 1-999"),
                              (("56", "--dossier", "56K0009"), "dossier 56K0009 is not stored"), (("56", "--dossier", "55K0007"), "not the code of a dossier of legislature 56"),
                              (("56", "--dossier", "x"), "not the code of a dossier")):
            with self.subTest(args=args), self.assertRaisesMessage(CommandError, message):
                call_command("cross_check", *args, stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command("cross_check", "56", "--check", "nonsense", stdout=StringIO())
        self.assertEqual(CrossCheck.objects.count(), 0)

    def test_a_missing_stored_copy_ends_the_run_with_an_error_and_stores_nothing_for_that_unit(self):
        self.load()
        digest = Document.objects.get(code_raw="56K0007004").text.snapshot.sha256
        path = archive.archive_path(digest)
        path.chmod(0o600)
        path.unlink()
        out, err = StringIO(), StringIO()
        with self.assertRaisesMessage(CommandError, "unit(s) could not be computed; nothing was stored for them"):
            call_command("cross_check", "56", stdout=out, stderr=err)
        self.assertIn("pdf-text 56K7 004: the stored copy of 56K0007004 cannot be read", err.getvalue())
        self.assertFalse(CrossCheck.objects.filter(kind__in=("pdf-text", "document-facts"), key="004").exists())
        self.assertTrue(CrossCheck.objects.filter(kind="pdf-text", key="001").exists())  # the other units were made
        self.assertIn("pdf-text: 2 compared", out.getvalue())

    def test_a_file_with_a_page_the_second_reader_cannot_load_is_stored_as_not_comparable(self):
        self.load(sheets_too=True)
        digests = {code: Document.objects.get(code_raw=code).text.snapshot.sha256 for code in ("56K0007004", "56K0007002")}
        bad = unloadable_page()

        def load(digest, what):
            return bad if digest in digests.values() else archive.load(digest)

        with mock.patch.object(outcome, "load_copy", side_effect=load):
            out = self.check()  # the run goes on: no traceback, totals printed
        self.assertIn("stored for legislature 56", out)
        text = self.row("pdf-text", "004")
        self.assertEqual((text.verdict, text.methods[1]["answer"]), (UNANSWERED, None))
        self.assertIn("PDFium cannot read page 2 of 2: Failed to load page", text.methods[1]["reason"])
        self.assertIn("The second reader gives no text: PDFium cannot read page 2 of 2", text.summary)
        self.assertEqual(self.row("pdf-text", "001").verdict, AGREE)  # the units after it were computed
        sheet = self.row("amendment-numbers", "002")
        self.assertEqual((sheet.verdict, [m["answer"] for m in sheet.methods[1:]]), (UNANSWERED, [None, None]))
        self.assertIn("0 computed", self.check().split("pdf-text:")[1].split("\n")[0])  # the unit has a row: it is not tried again on every run

    def test_an_error_nobody_foresaw_in_one_unit_is_listed_and_the_other_units_and_checks_are_still_computed(self):
        self.load()
        real = pdfwords.read_document
        doomed = Document.objects.get(code_raw="56K0007004").text.snapshot.sha256

        def read(raw, **kw):
            if archive.load(doomed) == raw:
                raise RuntimeError("a fault in the reader")
            return real(raw, **kw)

        out, err = StringIO(), StringIO()
        with mock.patch.object(pdfwords, "read_document", side_effect=read), self.assertRaisesMessage(CommandError, "1 unit(s) could not be computed; nothing was stored for them"):
            call_command("cross_check", "56", stdout=out, stderr=err)
        self.assertIn("pdf-text 56K7 004: RuntimeError: a fault in the reader", err.getvalue())
        self.assertFalse(CrossCheck.objects.filter(kind="pdf-text", key="004").exists())
        self.assertEqual(sorted(CrossCheck.objects.filter(kind="pdf-text").values_list("key", flat=True)), ["001", "005"])
        for kind in ("document-facts", "page-rules", "change-counts"):  # the checks after it ran
            self.assertTrue(CrossCheck.objects.filter(kind=kind).exists(), kind)
        self.assertIn("stored for legislature 56", out.getvalue())

    def test_only_a_bookmark_beside_the_first_way_is_not_agreement(self):
        self.load()
        with mock.patch.object(bounds, "by_article_run", side_effect=NoAnswer("the Dutch and the French run of articles found do not stand in the same part of the document")), \
                mock.patch.object(bounds, "by_alignment", side_effect=NoAnswer("no adopted text of the dossier is stored with its own text")):
            self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual([name for name, answer in self.answers(main).items() if answer], [FIRST, BOOKMARKS])
        # A bookmark gives pages: nothing has confirmed the first or the last paragraph, so this is never "agree".
        self.assertEqual((main.verdict, main.measure, main.detail["paragraph_methods"], main.detail["pages_only"]), (TOLERANCE, 0, 1, True))
        self.assertEqual(main.summary, "No other method gives paragraphs. The PDF's bookmark puts the bill on pages 6 to 7: the first way's text starts on the first of "
                         "them and ends within them. A bookmark gives pages, not paragraphs: no method confirms the first or the last paragraph.")
        self.assertNotIn("same first and last paragraph", main.summary)
        line = unescape(self.client.get("/d/56K7/").content.decode())
        line = line[line.index('id="cross-check"'):].split("</p>")[0]
        self.assertIn("document 001: no second program method gives paragraphs; the text lies on the pages the PDF's bookmark gives", line)
        self.assertNotIn("program methods agree", line.split("Agreement of methods")[0])
        listed = self.client.get("/checks/56/?check=version-bounds&verdict=tolerance").content.decode()
        row = listed[listed.index('id="c-56K7-version-bounds-001"'):].split("</article>")[0]
        self.assertIn('<span class="tag">on the pages the PDF&#x27;s bookmark gives; no paragraph compared</span>', row)  # words of its own
        self.assertNotIn("agree", row.split("<table")[0])
        self.assertEqual(self.row("version-bounds", "004").verdict, UNANSWERED)  # an adopted text has no bookmark: only the first way answered
        self.assertEqual(self.row("version-bounds", "004").summary, "Only the first way answered.")

    def test_only_a_bookmark_beside_the_first_way_and_the_text_not_on_its_pages_is_a_disagreement(self):
        self.load(**{"56K0007001": government_bill(bill_bookmark=3)})  # the typesetting marks the page of the preliminary draft as the bill
        with mock.patch.object(bounds, "by_article_run", side_effect=NoAnswer("no article 1")), \
                mock.patch.object(bounds, "by_alignment", side_effect=NoAnswer("no adopted text of the dossier is stored with its own text")):
            self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual((main.verdict, main.measure, main.detail["pages_only"], main.detail["inside_bookmark"]), (DISAGREE, 1, True, False))
        self.assertEqual(main.summary, "No other method gives paragraphs. The PDF's bookmark puts the bill on pages 4 to 4, and the first way's text (pages 6 to 7) "
                         "does not start on the first of them and end within them.")

    def test_a_document_of_the_other_house_is_keyed_by_its_full_code_in_every_check(self):
        self.load()
        main = Document.objects.get(code_raw="56K0007001")
        senate = Document(dossier=main.dossier, code_raw="56S0121001", body="S", number="001")
        self.assertEqual((runner.unit_key(main), runner.unit_key(senate)), ("001", "56S0121001"))

    def test_an_amended_last_article_leaves_the_end_open_and_is_not_counted_as_agreement(self):
        # The last article reads otherwise in the adopted text: the shared wording stops before it and cannot say where the text ends.
        amended = (*ARTICLES[:-1], ("Le Roi fixe la date à laquelle chacun des articles produit ses effets.", "De Koning bepaalt de datum waarop elk van de artikelen uitwerking heeft."))
        self.load(**{"56K0007004": adopted_text(articles=amended)})
        self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual(main.detail["against_first"], {ARTICLE_RUN: [0, 0], WORDING: [0, 0]})
        self.assertEqual((main.verdict, main.measure, main.detail["unconfirmed_blocks"], main.detail["paragraph_methods"]), (AGREE, 0, [0, 4], 2))
        self.assertIn("The wording shared with another document cannot say where the text ends, because the words there are not shared: it allows the last paragraph the first way gives and does not confirm it.", main.summary)
        line = self.client.get("/d/56K7/").content.decode()
        self.assertIn("document 001: 2 of 3 program methods agree on the first and the last paragraph; the wording shared with another document "
                      "stops before an edge of the text and leaves that open; the text lies on the pages", line)
        # A last paragraph that differs is a disagreement however small: here the stored version ends one paragraph early.
        stage = TextStage.objects.get(document__code_raw="56K0007001")
        TextStage.objects.filter(pk=stage.pk).update(to_anchor=next(m["answer"] for m in main.methods if m["name"] == WORDING)["to"])
        self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual((main.verdict, main.detail["ends_apart"]), (DISAGREE, 2))
        line = self.client.get("/d/56K7/").content.decode()
        self.assertIn("document 001: the 4 program methods disagree: see the check", line)
        self.assertIn('class="gap" id="cross-check"', line)

    def test_number_and_date_say_so_when_the_second_reader_cannot_open_the_file(self):
        import pypdfium2

        self.load()
        with mock.patch.object(facts, "read_keywords", side_effect=pypdfium2.PdfiumError("Failed to load document (PDFium: Data format error).")):
            self.check("--check", "document-facts")
        properties = self.row("document-facts", "001").methods[2]
        self.assertEqual((properties["answer"], properties["reason"]), (None, "PDFium cannot open the file: Failed to load document (PDFium: Data format error)."))
        self.assertEqual(self.row("document-facts", "001").verdict, AGREE)  # dossier page and first page still agree

    def test_a_check_named_twice_runs_once(self):
        self.load()
        out = self.check("--check", "version-bounds", "--check", "version-bounds")
        self.assertEqual(out.count("version-bounds: 3 computed, 0 already current"), 1)
        self.assertNotIn("version-bounds: 0 computed", out)

    def test_documents_of_the_senate_with_one_number_in_one_dossier_each_keep_a_row(self):
        from legislation.models import DocumentText

        self.load()
        main = Document.objects.get(code_raw="56K0007001")
        for code in ("56S0121001", "56S0234001"):  # as on the page of 56K702: several documents of the Senate, all numbered 001
            senate = Document.objects.create(dossier=main.dossier, snapshot=main.snapshot, code_raw=code, body="S", number="001", type_label="WETSONTWERP")
            DocumentText.objects.create(document=senate, snapshot=main.text.snapshot, page_count=main.text.page_count, extractor_version=main.text.extractor_version)
        self.assertIn("pdf-text: 5 computed, 0 already current", self.check("--check", "pdf-text"))
        rows = dict(CrossCheck.objects.filter(kind="pdf-text", document__body="S").values_list("key", "document__code_raw"))
        self.assertEqual(rows, {"56S0121001": "56S0121001", "56S0234001": "56S0234001"})
        self.assertEqual(self.row("pdf-text", "001").document, main)  # the Chamber's own document keeps its number as key
        self.assertIn("pdf-text: 0 computed, 5 already current", self.check("--check", "pdf-text"))  # no row is overwritten in turn

    def test_bookmark_on_another_part_of_the_file_is_a_disagreement(self):
        self.load(**{"56K0007001": government_bill(bill_bookmark=3)})  # the typesetting marks the page of the preliminary draft as the bill
        self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual(self.answers(main)[BOOKMARKS], {"first_page": 4, "last_page": 4})
        self.assertEqual((main.verdict, main.detail["inside_bookmark"], main.detail["alone"]), (DISAGREE, False, BOOKMARKS))
        self.assertIn("The PDF's bookmark puts the bill on pages 4 to 4, and not every answer starts on the first of them", main.summary)
        self.assertIn("Without the bookmarks of the PDF the other methods agree.", main.summary)

    def test_articles_that_go_on_after_what_the_first_way_takes_for_an_annex_are_a_disagreement(self):
        after = (("Annexe", "Bijlage"), ("Liste des médicaments visés par la loi", "Lijst van de door de wet bedoelde geneesmiddelen"),
                 ("Art. 5", "Art. 5"), ("Le ministre publie la liste chaque année.", "De minister maakt de lijst elk jaar bekend."))
        self.load(**{"56K0007004": adopted_text(after=after)})
        self.check("--check", "version-bounds")
        adopted = self.row("version-bounds", "004")
        answers = self.answers(adopted)
        self.assertEqual((answers[FIRST]["to_page"], answers[ARTICLE_RUN]["to_page"]), (3, 4))  # the first way stops at "Bijlage", the articles run on
        self.assertEqual(answers[ARTICLE_RUN]["to_text"], "De minister maakt de lijst elk jaar bekend.")
        # The shared wording stops at "Bijlage" too, but what follows is shared by no document: it allows both ends and names neither way.
        self.assertEqual((adopted.verdict, adopted.detail["beyond_tolerance"]), (DISAGREE, [ARTICLE_RUN]))
        self.assertNotIn("alone", adopted.detail)
        self.assertEqual(adopted.measure, adopted.detail["against_first"][ARTICLE_RUN][1])
        self.assertIn("the run of numbered articles ends 8 blocks later", adopted.summary)

    def test_a_document_no_version_was_found_in_says_what_the_other_ways_found(self):
        broken = government_bill().replace(b"Donn\xe9 \xe0 Bruxelles, le 18 mai 2026", b"Fait a Bruxelles un jour de mai").replace(b"Gegeven te Brussel, 18 mei 2026", b"Gedaan te Brussel op een dag")
        self.load(**{"56K0007001": broken})
        self.assertFalse(TextStage.objects.filter(document__number="001").exists())
        self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual((main.verdict, self.answers(main)[FIRST], self.answers(main)[ARTICLE_RUN]), (UNANSWERED, None, None))
        self.assertIn("The first way gives no first and last paragraph (no version found:", main.summary)
        self.assertEqual(self.answers(main)[BOOKMARKS], {"first_page": 6, "last_page": 7})  # the file still says where the bill is

    def test_stored_text_that_differs_from_the_second_reading_is_a_disagreement(self):
        from legislation.models import TextBlock

        self.load()
        block = TextBlock.objects.filter(doc_text__document__number="004", page=3, role="body", text__startswith="Deze wet regelt").get()
        TextBlock.objects.filter(pk=block.pk).update(text=block.text[::-1])  # as on a rotated page: the letters are there, the order is not
        self.check("--check", "pdf-text")
        row = self.row("pdf-text", "004")
        self.assertEqual((row.verdict, row.detail["only_stored"], row.detail["only_second"], row.detail["lines_apart"], row.detail["lines_backwards"]), (DISAGREE, 0, 0, 2, 2))
        self.assertIn("2 of them read backwards", row.summary)
        self.assertEqual(row.detail["worst_pages"][0]["page"], 3)
        self.assertEqual(self.row("pdf-text", "001").verdict, AGREE)


class PageTests(Base):
    def setUp(self):
        super().setUp()
        after = (("Annexe", "Bijlage"), ("Liste des médicaments visés par la loi", "Lijst van de door de wet bedoelde geneesmiddelen"),
                 ("Art. 5", "Art. 5"), ("Le ministre publie la liste chaque année.", "De minister maakt de lijst elk jaar bekend."))
        self.load(**{"56K0007004": adopted_text(after=after)})

    def test_page_counts_per_check_and_lists_the_disagreements_first_with_the_answers_side_by_side(self):
        empty = self.client.get("/checks/56/")
        self.assertContains(empty, "No cross-check is stored for this legislature yet")
        self.check()
        response = self.client.get("/checks/56/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Agreement of program methods is evidence, not proof, and no editor has checked these rows.", html)
        self.assertIn('<a href="?check=version-bounds&amp;verdict=disagree#rows">1<span class="vh"> rows where the methods disagree', html)
        self.assertIn('<a href="?check=version-bounds&amp;verdict=agree#rows">1<span', html)
        # The default list is the disagreements of the start and end check: one row, the adopted text.
        self.assertIn("Where a version of the text starts and ends in its document: methods disagree", html)
        self.assertIn('id="c-56K7-version-bounds-004"', html)
        self.assertNotIn('id="c-56K7-version-bounds-001"', html)
        for needed in ('<a href="/d/56K7/">56K7</a>', '<a href="/d/56K7/compare/">comparison of the versions</a>', '<a href="/d/56K7/doc/004/">text of 56K0007004 on this site</a>',
                       '<a href="https://www.dekamer.be/FLWB/PDF/56/0007/56K0007004.pdf">official PDF of 56K0007004</a>', "run of numbered articles", "stagefinder-0.7",
                       bounds.ARTICLE_RUN, "De minister maakt de lijst elk jaar bekend.", "ends 8 blocks later"):
            self.assertIn(needed, html)
        self.assertIn('href="/d/56K7/doc/004/#p3-1">first paragraph, p3-1</a>', html)
        self.assertNotIn("verified", html.lower())
        self.assertNotIn("checked by an editor", html.replace("no editor has checked", ""))

    def test_lists_by_check_verdict_and_dossier_and_refuses_what_it_cannot_read(self):
        self.check()
        within = self.client.get("/checks/56/?check=version-bounds&verdict=agree").content.decode()
        self.assertIn('id="c-56K7-version-bounds-001"', within)
        self.assertIn("pages 6 to 7 of the file", within)
        pointer = self.client.get("/checks/56/?check=version-bounds&verdict=unanswered").content.decode()
        self.assertIn("says its text is that of document 004", pointer)
        self.assertIn("<em>no answer</em>: not run: the document only says that its text is that of another document", pointer)
        one = self.client.get("/checks/56/?dossier=56K7").content.decode()
        self.assertIn("All checks of dossier 56K7", one)
        for kind in ("version-bounds", "pdf-text", "document-facts", "page-rules", "change-counts"):
            self.assertIn(f'id="c-56K7-{kind}-', one)
        # The rules have one source: their row says so beside it in every view, and is not worded as agreement of methods.
        rules = one[one.index('id="c-56K7-page-rules-"'):].split("</article>")[0]
        self.assertIn('<span class="tag">no rule is broken</span>', rules)
        self.assertIn("One source: the dossier page as read. This is not a second reading, and no method agrees with another here.", rules)
        self.assertIn("What each rule gives for 56K7", rules)
        self.assertIn("<em>not tested</em>: the page prints no date of publication", rules)
        self.assertNotIn("methods agree", rules)
        listed = self.client.get("/checks/56/?check=page-rules").content.decode()  # its own verdicts; "a rule is broken" first
        self.assertIn("The dossier page against its own rules: a rule is broken", listed)
        self.assertIn("No row of this check has this verdict.", listed)
        kept = self.client.get("/checks/56/?check=page-rules&verdict=holds").content.decode()
        self.assertIn('id="c-56K7-page-rules-"', kept)
        self.assertIn("One source: the dossier page as read. This is not a second reading, and no method agrees with another here.", kept[kept.index('id="c-56K7-page-rules-"'):].split("</article>")[0])
        totals = one[one.index('id="check-totals"'):one.index('id="rows"')]
        self.assertNotIn("The dossier page against its own rules", totals.split('id="rule-totals"')[0])  # not in the table of agreeing methods
        self.assertIn('<a href="?check=page-rules&amp;verdict=holds#rows">1<span class="vh"> dossier pages that break no rule', totals)
        self.assertIn("unchanged 5, reworded 0, moved 0, removed 0, added 0", one)
        self.assertIn('<a href="/d/56K7/compare/?from=d001&amp;to=d005&amp;lang=nl">the comparison counted</a>', one)
        self.assertIn("official dossier page", one)
        for address, status in (("/checks/56/?check=nonsense", 400), ("/checks/56/?verdict=maybe", 400), ("/checks/56/?sort=1", 400), ("/checks/56/?check=pdf-text&check=page-rules", 400), ("/checks/56/?check=page-rules&verdict=agree", 400),
                                ("/checks/56/?check=pdf-text&verdict=holds", 400),
                                ("/checks/56/?dossier=56K9", 404), ("/checks/56/?dossier=x", 404), ("/checks/99/", 404), ("/checks/56/?page=99", 200)):
            with self.subTest(address=address):
                self.assertEqual(self.client.get(address).status_code, status)
        self.assertEqual(self.client.post("/checks/56/").status_code, 405)
        self.assertContains(self.client.get("/overview/56/"), '<a href="/checks/56/">Each step of the reading done a second way by program')

    def test_dossier_and_comparison_pages_say_what_the_methods_say_beside_the_notice_about_editors(self):
        for address in ("/d/56K7/", "/d/56K7/compare/"):
            with self.subTest(address=address, state="before the command ran"):
                html = self.client.get(address).content.decode()
                self.assertIn("document 001: not cross-checked since this version was last stored", html)
        self.check()
        for address in ("/d/56K7/", "/d/56K7/compare/"):
            with self.subTest(address=address):
                html = self.client.get(address).content.decode()
                line = unescape(html[html.index('id="cross-check"'):].split("</p>")[0])
                self.assertIn("document 001: 3 of 3 program methods agree on the first and the last paragraph; "
                              "the text lies on the pages the PDF's bookmark gives", line)
                self.assertIn("document 004: the 3 program methods disagree: see the check", line)
                self.assertNotIn("document 005", line)  # it only says its text is that of another document
                self.assertIn("Agreement of methods is evidence, not proof, and no editor has checked it.", line)
                self.assertIn('<a href="/checks/56/?dossier=56K7#rows">', line)
                self.assertIn("not checked by an editor", html)  # the existing notice stays
        # The version was stored again with another first paragraph: the stored check is not shown as the check of this version.
        TextStage.objects.filter(document__number="001").update(from_anchor="p6-13")
        self.assertIn("document 001: not cross-checked since this version was last stored", self.client.get("/d/56K7/").content.decode())
        self.assertNotIn('id="cross-check"', self.client.get("/d/56K7/compare/", headers={"HX-Request": "true"}).content.decode())  # outside the fragment

    def test_the_line_names_the_one_method_that_differs(self):
        # So a reader can tell this from methods that all differ; it stays a disagreement.
        self.check()
        row = CrossCheck.objects.get(kind="version-bounds", key="004")
        CrossCheck.objects.filter(pk=row.pk).update(detail={**row.detail, "alone": ARTICLE_RUN})
        self.assertIn("document 004: the 3 program methods disagree (only the run of numbered articles differs): see the check",
                      self.client.get("/d/56K7/").content.decode())

    def test_agreement_without_a_second_mark_is_counted_apart_and_said(self):
        self.check()
        rows = CrossCheck.objects.filter(kind="version-bounds")
        agree = rows.filter(verdict=AGREE).count()
        self.assertEqual(next(row for row in runner.totals(56) if row["kind"] == "version-bounds")["on_one_mark"], 0)
        self.assertNotContains(self.client.get("/checks/56/"), 'id="one-mark"')
        rows.exclude(verdict=AGREE).update(detail={"last_paragraph_rests_on": "end-of-document"})  # not among the rows that agree
        check = rows.get(document__number="001")
        check.detail = {**check.detail, "last_paragraph_rests_on": "end-of-document", "annex_counts_once": True}
        check.save()
        self.assertEqual(next(row for row in runner.totals(56) if row["kind"] == "version-bounds")["on_one_mark"], 1)
        self.assertContains(self.client.get("/checks/56/"), f"in 1 of the {agree} rows that agree, no second method confirms the last paragraph")
        line = unescape(self.client.get("/d/56K7/").content.decode())
        self.assertIn("no second method confirms the last paragraph: the document prints no closing line", line)
        self.assertIn("for the last paragraph two of them count as one", line)
        check.detail = {key: value for key, value in check.detail.items() if key != "last_paragraph_rests_on"} | {"ends_like": "004"}
        check.save()
        self.assertIn("; document 004 ends with the same paragraph", unescape(self.client.get("/d/56K7/").content.decode()))
        check.detail = {**check.detail, "last_paragraph_rests_on": "end-of-document"}
        check.save()
        out = StringIO()
        call_command("cross_check", "56", "--check", "change-counts", stdout=out)
        self.assertIn(f"all methods agree {agree} (of which 1 with no second method for the last paragraph)", out.getvalue())


class DataTests(Base):
    def test_csv_file_and_dossier_json_carry_the_rows(self):
        import json

        self.load()
        self.assertEqual(self.client.get("/api/v1/dossiers/56K7/").json()["cross_checks"], [])
        self.check()
        response = self.client.get("/downloads/cross_checks.csv")
        self.assertEqual(response.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))
        self.assertEqual(len(rows), CrossCheck.objects.count())
        main = next(r for r in rows if r["check"] == "version-bounds" and r["document"] == "56K0007001")
        self.assertEqual((main["dossier"], main["verdict"], main["methods_answered"], main["difference"], main["origin"], main["language"]), ("56K7", "agree", "4", "0", "software", ""))
        answers = json.loads(main["answers"])
        self.assertEqual([a["name"] for a in answers], [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS])
        self.assertEqual(answers[3]["answer"], {"first_page": 6, "last_page": 7})
        self.assertEqual(main["source_url"], "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007001.pdf")
        self.assertEqual(len(main["source_sha256"]), 64)
        rules = next(r for r in rows if r["check"] == "page-rules")
        self.assertEqual((rules["document"], rules["verdict"], rules["methods_answered"], rules["source_url"]), ("", "holds", "4", "https://www.dekamer.be/flwb/html/56/N/56K0007.html"))
        self.assertNotIn("agree", {r["verdict"] for r in rows if r["check"] == "page-rules"})  # one source: never counted as agreement of methods
        self.assertEqual(sorted(r["language"] for r in rows if r["check"] == "change-counts"), ["fr", "nl"])
        self.assertContains(self.client.get("/downloads/"), 'id="dict-cross_checks"')
        entries = self.client.get("/api/v1/dossiers/56K7/").json()["cross_checks"]
        self.assertEqual(len(entries), len(rows))
        entry = next(e for e in entries if e["check"] == "version-bounds" and e["document"] == "56K0007001")
        self.assertEqual((entry["verdict"], entry["difference"], [m["name"] for m in entry["methods"]]), ("agree", 0, [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS]))
        self.assertTrue(entry["compared_at"] and entry["summary"])
        # A release freezes what the dossier states; the cross-checks are remade at any time and are in no release.
        from releases.export import export_dossier

        self.assertNotIn("cross_checks", export_dossier(Document.objects.get(code_raw="56K0007001").dossier))
