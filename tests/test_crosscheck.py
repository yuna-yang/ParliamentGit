"""The second and third ways of each extraction step (pure), and the command that runs them over stored data.

Every document is built here: nothing is fetched and no official PDF is used.
"""
import csv
import io
from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from crosscheck import bounds, counts, facts, pdfwords, runner, sheets
from crosscheck.bounds import NoAnswer, Span
from crosscheck.models import AGREE, DISAGREE, TOLERANCE, UNANSWERED, CrossCheck
from legislation.models import TextStage
from legislation.stagefinder import find_in_main
from sources import archive
from sources.models import Document

from .crosscheck_builder import adopted_text, amendment_sheet, government_bill, government_page
from .pdf_builder import pdf
from .test_bulkamendments import BulkAmendmentBase
from .test_stagefinder import blocks, pointer_pdf

FIRST, ARTICLE_RUN, WORDING, BOOKMARKS = runner.FIRST_WAY, "run of numbered articles", "wording shared with another document", "bookmarks of the PDF"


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
        self.assertEqual(bounds.by_article_run(bl), Span(article_1, last))
        # The first way starts at the heading of the chapter, four blocks earlier, and ends at the same paragraph.
        found = find_in_main(bl, "WETSONTWERP - KAMER")
        self.assertEqual((found.from_anchor, found.to_anchor), (bl[chapter].anchor, bl[last].anchor))
        self.assertEqual(article_1 - chapter, 4)
        runs = bounds.article_runs(bl, "nl")
        self.assertEqual([(r.articles, r.closed_at is not None) for r in runs], [(2, False), (3, False), (3, True)])  # memorandum, draft, bill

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
        self.assertEqual(bounds.by_alignment(bl, adopted, in_order=True), Span(chapter, last))

    def test_it_ends_where_the_two_documents_stop_saying_the_same(self):
        bl, chapter, _, last = hefboom()
        amended = text_rows(3)[:-2] + [(3, "nl", "De Koning bepaalt de datum waarop elk van de artikelen uitwerking heeft."),
                                       (3, "fr", "Le Roi fixe la date à laquelle chacun des articles produit ses effets.")]
        self.assertEqual(bounds.by_alignment(bl, blocks(*amended), in_order=True), Span(chapter, last - 2))  # shorter, by the reworded last article

    def test_a_text_printed_twice_in_a_row_is_two_runs_and_the_later_one_is_the_text(self):
        def copy(page):
            rows = []
            for n in range(1, 31):
                rows += [(page, "nl", "Artikel 1" if n == 1 else f"Art. {n}"),
                         (page, "nl", f"In artikel {100 + n} van de wet van 3 juli 1978 wordt het bedrag {n * 7} vervangen door het bedrag {n * 9}.")]
            return rows
        front = [(1, "nl", "WETSONTWERP"), (2, "nl", "Afkortingen")]
        bl = blocks(*front, *copy(3), *copy(6))
        self.assertEqual(bounds.by_alignment(bl, blocks(*front, *copy(3)), in_order=True), Span(2 + 60, 2 + 119))
        # Read without regard to order (an adopted text against several other documents) the two copies are one run.
        self.assertEqual(bounds.by_alignment(bl, blocks(*front, *copy(3))), Span(2, 2 + 119))

    def test_no_shared_wording_is_no_answer(self):
        bl, *_ = hefboom()
        with self.assertRaisesMessage(NoAnswer, "shares enough wording"):
            bounds.by_alignment(bl, blocks((3, "nl", "Een heel andere tekst over visserij en landbouw in de Noordzee, zonder enig verband.")), in_order=True)
        with self.assertRaisesMessage(NoAnswer, "first two pages"):
            bounds.by_alignment(bl, blocks((1, "nl", "Tekst aangenomen"), (2, "nl", "Afkortingen")))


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
        self.assertEqual((coded.coded, coded.apart), (1, 1))
        self.assertEqual(pdfwords.compare_page(["kort"], "iets anders").lines, 0)  # a short line could stand anywhere by chance

    def test_second_reader_reads_a_built_file_and_refuses_what_is_no_pdf(self):
        self.assertEqual([text.strip() for text in pdfwords.read_pages(pdf([[(50, 100, "eerste bladzijde")], [(50, 100, "tweede bladzijde")]]))],
                         ["eerste bladzijde", "tweede bladzijde"])
        with self.assertRaisesMessage(pdfwords.SecondReadError, "cannot open"):
            pdfwords.read_pages(b"this is not a PDF file")


class CountTests(SimpleTestCase):
    A, B, C = ("De Koning bepaalt de nadere regels van het toezicht door de bevoegde dienst.", "Het plafond wordt verhoogd tot duizend euro per jaar.",
               "Deze wet treedt in werking de dag van haar bekendmaking in het Belgisch Staatsblad.")

    def test_a_moved_paragraph_is_unchanged_when_the_order_is_left_out(self):
        self.assertEqual(counts.count_unordered([self.A, self.B, self.C], [self.C, self.A, self.B]), {"unchanged": 3, "reworded": 0, "removed": 0, "added": 0})

    def test_reworded_removed_and_added(self):
        reworded = self.B.replace("duizend", "negenhonderd")
        self.assertEqual(counts.count_unordered([self.A, self.B, self.C], [self.A, reworded, "Een geheel nieuw artikel over iets anders dat nergens op lijkt."]),
                         {"unchanged": 1, "reworded": 1, "removed": 1, "added": 1})

    def test_a_hyphen_at_a_line_end_and_the_kind_of_quotation_mark_do_not_make_a_change_but_a_word_does(self):
        self.assertEqual(counts.count_unordered(["de geplande inspannin-gen om het “quotum” te halen"], ["de geplande inspannin\u00ad gen om het \"quotum\" te halen"])["unchanged"], 1)
        self.assertEqual(counts.count_unordered(["Het bedrag is 100 euro."], ["Het bedrag is 200 euro."]), {"unchanged": 0, "reworded": 1, "removed": 0, "added": 0})
        self.assertEqual(counts.count_unordered(["Een zin.", "Een zin."], ["Een zin."]), {"unchanged": 1, "reworded": 0, "removed": 1, "added": 0})  # counted as often as printed


class FactTests(SimpleTestCase):
    def test_dates_printed_in_dutch_and_french(self):
        self.assertEqual(facts.printed_date("19 mei 2026"), ("nl", date(2026, 5, 19)))
        self.assertEqual(facts.printed_date("1er  août 2025"), ("fr", date(2025, 8, 1)))
        for line in ("Brussel, 19 mei 2026", "31 februari 2026", "19 May 2026", "mei 2026"):
            self.assertIsNone(facts.printed_date(line), line)

    def test_cover_gives_every_number_and_date_it_prints(self):
        cover = facts.cover_facts(["DOC 56 1550/001 1"], ["WETSONTWERP", "19 mei 2026", "19 mai 2026", "houdende de uitvoering van het hefboomplan"])
        self.assertEqual(cover, {"numbers": [(56, 1550, "001")], "dates": {"nl": [date(2026, 5, 19)], "fr": [date(2026, 5, 19)]}})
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
        self.assertEqual([r["holds"] for r in empty], [True] * 5)  # a rule whose values the page does not print holds


class SheetTests(SimpleTestCase):
    def test_headings_are_counted_per_language_and_a_decree_number_is_none(self):
        found = sheets.heading_numbers(["Nr. 1 van de heer Tester\r\nArt. 3\r\nN° 1 de M. Tester\r\nnr. 38 van 27 juli 1967 houdende inrichting van het sociaal statuut",
                                        "Nr. 2 van de dames Schlitz en De Sutter\r\nNr° 2 de Mmes Schlitz et De Sutter\r\nN 3 de M. Boukili\r\nNr. 3 van de heer Boukili"])
        self.assertEqual(found, {"nl": [1, 2, 3], "fr": [1, 2, 3]})


class Base(BulkAmendmentBase):
    def load(self, sheets_too=False, **bodies):
        s = self.site({7: government_page(7)}, **({"56K0007001": government_bill(), "56K0007004": adopted_text(), "56K0007005": pointer_pdf(),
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
        self.assertIn("version-bounds: 3 compared; all methods agree 0, within tolerance 2, disagree 0, not comparable 1", out)
        self.assertIn("pdf-text: 4 compared; all methods agree 4, within tolerance 0, disagree 0, not comparable 0", out)
        self.assertIn("document-facts: 4 compared; all methods agree 2, within tolerance 0, disagree 0, not comparable 2", out)
        self.assertIn("page-rules: 1 compared; all methods agree 1,", out)
        self.assertIn("change-counts: 2 compared; all methods agree 2,", out)
        self.assertIn("amendment-numbers: 1 compared; all methods agree 1,", out, [(c.summary, c.methods) for c in CrossCheck.objects.filter(kind="amendment-numbers")])
        main = self.row("version-bounds", "001")
        answers = self.answers(main)
        # "HOOFDSTUK 1" stands on pages 3, 4 and 6: every way puts the bill on page 6, and the bookmarks agree.
        self.assertEqual([m["name"] for m in main.methods], [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS])
        self.assertEqual((answers[FIRST]["from_text"], answers[FIRST]["from_page"], answers[FIRST]["to_page"]), ("CHAPITRE 1er", 6, 7))
        self.assertEqual((answers[ARTICLE_RUN]["from_text"], answers[ARTICLE_RUN]["from_page"]), ("Article 1er", 6))
        self.assertEqual((answers[WORDING]["from"], answers[WORDING]["to"], answers[WORDING]["aligned_with"]), (answers[FIRST]["from"], answers[FIRST]["to"], "document 004"))
        self.assertEqual(answers[BOOKMARKS], {"first_page": 6, "last_page": 7})
        self.assertEqual((main.verdict, main.measure, main.answered), (TOLERANCE, 4, 4))
        self.assertIn("the run of numbered articles starts 4 blocks later", main.summary)
        self.assertEqual(main.detail["against_first"][ARTICLE_RUN], [4, 0])
        self.assertTrue(all(m["version"] and m["shares"] for m in main.methods))
        stage = TextStage.objects.get(document__number="001")
        self.assertEqual((answers[FIRST]["from"], answers[FIRST]["to"]), (stage.from_anchor, stage.to_anchor))  # the first way is what the site shows
        pointer = self.row("version-bounds", "005")
        self.assertEqual((pointer.verdict, self.answers(pointer)[FIRST]), (UNANSWERED, {"same_as": "004"}))
        self.assertIn("its text is that of document 004", pointer.summary)
        facts_row = self.row("document-facts", "001")
        self.assertEqual((facts_row.verdict, [m["answer"] for m in facts_row.methods]),
                         (AGREE, [{"number": "56K0007/001", "date": "2023-11-24"}, {"number": "56K0007/001", "date_nl": "2023-11-24", "date_fr": "2023-11-24"},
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
                self.assertEqual((row.verdict, row.measure, row.answered), (AGREE, 0, methods))
                self.assertIn(f"{methods} methods give the same first and last paragraph", row.summary)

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
        # The dossier page is read again with another filing date: only what depends on it is computed again.
        Document.objects.filter(code_raw="56K0007004").update(filed_on=date(2025, 4, 9))
        out = self.check()
        self.assertIn("document-facts: 1 computed, 2 already current", out)
        self.assertIn("page-rules: 1 computed, 0 already current", out)
        self.assertIn("version-bounds: 0 computed, 3 already current", out)
        changed = self.row("document-facts", "004")
        self.assertEqual((changed.verdict, changed.measure), (DISAGREE, 1))
        self.assertEqual(changed.summary, "date: dossier page 2025-04-09, first page, Dutch 2025-04-04, first page, French 2025-04-04.")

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

    def test_bookmark_on_another_part_of_the_file_is_a_disagreement(self):
        self.load(**{"56K0007001": government_bill(bill_bookmark=3)})  # the typesetting marks the page of the preliminary draft as the bill
        self.check("--check", "version-bounds")
        main = self.row("version-bounds", "001")
        self.assertEqual(self.answers(main)[BOOKMARKS], {"first_page": 4, "last_page": 4})
        self.assertEqual((main.verdict, main.detail["inside_bookmark"], main.detail["alone"]), (DISAGREE, False, BOOKMARKS))
        self.assertIn("The PDF's bookmark puts the bill on pages 4 to 4, and not every answer starts on the first of them", main.summary)
        self.assertIn("Without the bookmarks of the PDF the other methods agree within the tolerance.", main.summary)

    def test_articles_that_go_on_after_what_the_first_way_takes_for_an_annex_are_a_disagreement(self):
        after = (("Annexe", "Bijlage"), ("Liste des médicaments visés par la loi", "Lijst van de door de wet bedoelde geneesmiddelen"),
                 ("Art. 5", "Art. 5"), ("Le ministre publie la liste chaque année.", "De minister maakt de lijst elk jaar bekend."))
        self.load(**{"56K0007004": adopted_text(after=after)})
        self.check("--check", "version-bounds")
        adopted = self.row("version-bounds", "004")
        answers = self.answers(adopted)
        self.assertEqual((answers[FIRST]["to_page"], answers[ARTICLE_RUN]["to_page"]), (3, 4))  # the first way stops at "Bijlage", the articles run on
        self.assertEqual(answers[ARTICLE_RUN]["to_text"], "De minister maakt de lijst elk jaar bekend.")
        self.assertEqual((adopted.verdict, adopted.detail["beyond_tolerance"], adopted.detail["alone"]), (DISAGREE, [ARTICLE_RUN], ARTICLE_RUN))
        self.assertEqual(adopted.measure, adopted.detail["against_first"][ARTICLE_RUN][1])
        self.assertIn("the run of numbered articles starts 4 blocks later and ends 8 blocks later", adopted.summary)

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
        self.assertIn('<a href="?check=version-bounds&amp;verdict=tolerance#rows">1<span', html)
        # The default list is the disagreements of the start and end check: one row, the adopted text.
        self.assertIn("Where a version of the text starts and ends in its document: methods disagree", html)
        self.assertIn('id="c-56K7-version-bounds-004"', html)
        self.assertNotIn('id="c-56K7-version-bounds-001"', html)
        for needed in ('<a href="/d/56K7/">56K7</a>', '<a href="/d/56K7/compare/">comparison of the versions</a>', '<a href="/d/56K7/doc/004/">text of 56K0007004 on this site</a>',
                       '<a href="https://www.dekamer.be/FLWB/PDF/56/0007/56K0007004.pdf">official PDF of 56K0007004</a>', "run of numbered articles", "stagefinder-0.2",
                       "article-run-0.1", "De minister maakt de lijst elk jaar bekend.", "ends 8 blocks later"):
            self.assertIn(needed, html)
        self.assertIn('href="/d/56K7/doc/004/#p3-1">first paragraph, p3-1</a>', html)
        self.assertNotIn("verified", html.lower())
        self.assertNotIn("checked by an editor", html.replace("no editor has checked", ""))

    def test_lists_by_check_verdict_and_dossier_and_refuses_what_it_cannot_read(self):
        self.check()
        within = self.client.get("/checks/56/?check=version-bounds&verdict=tolerance").content.decode()
        self.assertIn('id="c-56K7-version-bounds-001"', within)
        self.assertIn("pages 6 to 7 of the file", within)
        pointer = self.client.get("/checks/56/?check=version-bounds&verdict=unanswered").content.decode()
        self.assertIn("says its text is that of document 004", pointer)
        self.assertIn("<em>no answer</em>: not run: the document only says that its text is that of another document", pointer)
        one = self.client.get("/checks/56/?dossier=56K7").content.decode()
        self.assertIn("All checks of dossier 56K7", one)
        for kind in ("version-bounds", "pdf-text", "document-facts", "page-rules", "change-counts"):
            self.assertIn(f'id="c-56K7-{kind}-', one)
        self.assertIn("unchanged 6, reworded 0, removed 0, added 0", one)
        self.assertIn('<a href="/d/56K7/compare/?from=d001&amp;to=d005&amp;lang=nl">the comparison counted</a>', one)
        self.assertIn("official dossier page", one)
        for address, status in (("/checks/56/?check=nonsense", 400), ("/checks/56/?verdict=maybe", 400), ("/checks/56/?sort=1", 400), ("/checks/56/?check=pdf-text&check=page-rules", 400),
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
                line = html[html.index('id="cross-check"'):].split("</p>")[0]
                self.assertIn("document 001: 4 program methods agree within 6 blocks", line)
                self.assertIn("document 004: the 3 program methods disagree: see the check", line)
                self.assertNotIn("document 005", line)  # it only says its text is that of another document
                self.assertIn("Agreement of methods is evidence, not proof, and no editor has checked it.", line)
                self.assertIn('<a href="/checks/56/?dossier=56K7#rows">', line)
                self.assertIn("not checked by an editor", html)  # the existing notice stays
        # The version was stored again with another first paragraph: the stored check is not shown as the check of this version.
        TextStage.objects.filter(document__number="001").update(from_anchor="p6-13")
        self.assertIn("document 001: not cross-checked since this version was last stored", self.client.get("/d/56K7/").content.decode())
        self.assertNotIn('id="cross-check"', self.client.get("/d/56K7/compare/", headers={"HX-Request": "true"}).content.decode())  # outside the fragment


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
        self.assertEqual((main["dossier"], main["verdict"], main["methods_answered"], main["difference"], main["origin"], main["language"]), ("56K7", "tolerance", "4", "4", "software", ""))
        answers = json.loads(main["answers"])
        self.assertEqual([a["name"] for a in answers], [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS])
        self.assertEqual(answers[3]["answer"], {"first_page": 6, "last_page": 7})
        self.assertEqual(main["source_url"], "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007001.pdf")
        self.assertEqual(len(main["source_sha256"]), 64)
        rules = next(r for r in rows if r["check"] == "page-rules")
        self.assertEqual((rules["document"], rules["verdict"], rules["source_url"]), ("", "agree", "https://www.dekamer.be/flwb/html/56/N/56K0007.html"))
        self.assertEqual(sorted(r["language"] for r in rows if r["check"] == "change-counts"), ["fr", "nl"])
        self.assertContains(self.client.get("/downloads/"), 'id="dict-cross_checks"')
        entries = self.client.get("/api/v1/dossiers/56K7/").json()["cross_checks"]
        self.assertEqual(len(entries), len(rows))
        entry = next(e for e in entries if e["check"] == "version-bounds" and e["document"] == "56K0007001")
        self.assertEqual((entry["verdict"], entry["difference"], [m["name"] for m in entry["methods"]]), ("tolerance", 4, [FIRST, ARTICLE_RUN, WORDING, BOOKMARKS]))
        self.assertTrue(entry["compared_at"] and entry["summary"])
        # A release freezes what the dossier states; the cross-checks are remade at any time and are in no release.
        from releases.export import export_dossier

        self.assertNotIn("cross_checks", export_dossier(Document.objects.get(code_raw="56K0007001").dossier))
