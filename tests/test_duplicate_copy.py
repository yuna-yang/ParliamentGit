"""PDF-8: a file that holds its whole document twice (56K1538001). Only the first copy is stored, the site says so, the
pdf-text check confirms the second copy with PDFium's own text, and the other readings of the file see the first copy.

Every file is built here (tests/pdf_builder.py); nothing is fetched and no official PDF is used.
"""
import json
from datetime import datetime, timezone
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings

from crosscheck import about, bounds, outcome, parts
from crosscheck.models import AGREE, DISAGREE
from crosscheck.rules import text as text_rules
from legislation.handlers import store_text
from legislation.models import DocumentText, DocumentXml, TextBlock
from legislation.pdftext import EXTRACTOR_VERSION, BlockRec, extract_blocks, second_copy
from legislation.xmldoc import build_xml, render_html
from releases.export import document_entry
from releases.models import Release
from sources import archive
from sources.importer import import_case
from sources.models import Document, Dossier, ReviewItem, SourceSnapshot

from .crosscheck_builder import adopted_text, amendment_sheet, government_bill, government_page
from .pdf_builder import pdf, sized
from .test_bulktexts import BulkTextBase, Site
from .test_crosscheck import Base
from .test_downloads import rows_of
from .test_import_and_reader import ImportBase
from .test_pdfwords import EMBEDDED_CALIBRI
from .test_stagefinder import pointer_pdf

NOTE = "the file holds the document twice from page 4; the second copy is not stored"
WORDS = ("commissie verslag begroting toezicht dienst koning maatregel bedrag wijziging termijn vergoeding aanvraag "
         "beroep overheid instelling werknemer werkgever bijdrage kosten regeling").split()


def body(page: int, lines=12, word="") -> list:
    """A page of text of its own: `lines` lines, each of words that depend on the page and the line."""
    out = []
    for n in range(lines):
        picked = [WORDS[(page * 7 + n * 3 + i * (page + 2)) % len(WORDS)] for i in range(5)]
        out.append((50, 120 + 26 * n, " ".join([*picked, f"punt {page}.{n}", word]).strip()))
    return out


ONCE = [body(1), body(2), body(3)]


def rebroken(page: list) -> list:
    """The same words with one line broken otherwise, as the second copy of 56K1538001 breaks some of its lines."""
    x, y, text = page[0]
    first, rest = text.split(" ", 1)
    return [(x, y - 13, first), (x, y, rest), *page[1:]]


DOUBLED = [*ONCE, ONCE[0], rebroken(ONCE[1]), ONCE[2]]


# The last line of page 1 of the second copy stands at the top of its page 2, as a moved page break leaves it.
MOVED = [*ONCE, ONCE[0][:-1], [(50, 100, ONCE[0][-1][2]), *ONCE[1]], ONCE[2]]


def alike(first: str, second: str) -> list:
    """Two pages with the same long text and one line of their own each, as two amendments with one justification."""
    shared = [(x, y, text) for x, y, text in body(1, 24)]
    return [[*shared, (50, 760, first)], [*shared, (50, 760, second)]]


def found(pages, **kw):
    return second_copy(*extract_blocks(pdf(pages, **kw)))


class RuleTests(SimpleTestCase):
    def test_version(self):
        self.assertEqual(EXTRACTOR_VERSION, "pdftext-0.10-dev5")

    def test_a_file_that_holds_its_document_twice_is_found_though_a_line_breaks_otherwise(self):
        self.assertEqual(found(DOUBLED), 4)

    def test_a_repeated_bookmark_over_other_text_is_no_second_copy(self):
        code = "56K0007001"
        pages = [body(n) for n in range(1, 7)]
        self.assertIsNone(found(pages, bookmarks=[(f"{code}(R0007_1)", 0), (code, 3)]))

    def test_one_page_of_the_second_half_that_differs_is_no_second_copy(self):
        # Nearly all the words match (two long pages), but the short third page is another page.
        long_ = [body(1, 28), body(2, 28)]
        halves = [*long_, [(50, 120, "Bijlage met een tabel van de bedragen")], *long_, [(50, 120, "Coordinatie door de diensten opgesteld nadien")]]
        self.assertIsNone(found(halves))
        self.assertEqual(found([*halves[:3], *halves[:3]]), 4)

    def test_a_page_break_moved_in_the_second_copy_does_not_hide_it(self):
        self.assertEqual(found(MOVED), 4)

    def test_halves_that_differ_in_one_number_or_word_are_no_second_copy(self):
        self.assertEqual(found(alike("Nr. 1 Art. 5", "Nr. 1 Art. 5")), 2)  # the pages are long enough to count
        for first, second in (("Nr. 1 Art. 5", "Nr. 2 Art. 9"),
                              ("Nr. 1 Art. 2", "Nr. 2 Art. 1"),  # the same figures, on other places
                              ("de dienst mag", "de dienst moet"),
                              ("van 12 tot 21", "van 21 tot 12"),
                              ("bedrag 12 en 3", "bedrag 1 en 23")):
            self.assertIsNone(found(alike(first, second)), (first, second))

    def test_figures_that_change_places_over_a_moved_page_break_are_no_second_copy(self):
        # No page of the two halves holds the same letters as its counterpart, so only the numbers of the halves tell.
        pages = [body(1, 24), body(2, 24)]
        one = [*pages[0], (50, 760, "bedrag 12")], [(50, 100, "artikel 3"), *pages[1]]
        two = [*pages[0], (50, 760, "bedrag 1")], [(50, 100, "artikel 23"), *pages[1]]
        self.assertIsNone(found([*one, *two]))
        # Figures exchanged between two pages: the halves hold the same numbers, and no page the letters of its counterpart.
        two = [*pages[0], (50, 760, "bedrag 3")], [(50, 100, "artikel 12"), *pages[1]]
        one = [*pages[0], (50, 760, "bedrag 12")], [(50, 100, "artikel 3"), *pages[1]]
        self.assertIsNone(found([*one, *two]))

    def test_text_repeated_inside_a_document_is_no_second_copy(self):
        articles = body(2)
        self.assertIsNone(found([body(1), articles, body(3), articles]))  # an annex prints the articles again
        columns = [[(50, y, t[:40]), (308, y, t[:40])] for _, y, t in body(1)]
        self.assertIsNone(found([sum(columns, []), body(2)]))

    def test_short_files_and_odd_page_counts_are_left_alone(self):
        self.assertIsNone(found([body(1, 3), body(1, 3)]))  # under 100 words each: a form printed twice says nothing
        self.assertIsNone(found([body(1), body(1), body(1)]))
        self.assertIsNone(found([body(1)]))

    def test_pages_without_words_on_both_sides_match_and_on_one_side_do_not(self):
        def rec(page, text, role="body"):
            return BlockRec(page, 1, 0, 1, "nl", role, text, 0, 0, 1, 1)
        text = " ".join(WORDS * 6)
        self.assertEqual(second_copy(4, [rec(1, text), rec(3, text), rec(2, "reden", "not-text"), rec(4, "reden", "not-text")]), 3)
        self.assertIsNone(second_copy(4, [rec(1, text), rec(3, text), rec(4, "nieuw blad")]))


class Stored(TestCase):
    def store(self, pages, fonts=None, number="7", **kw):
        raw = pdf(pages, fonts=fonts, **kw)
        digest = archive.sha256_hex(raw)
        code = f"56K{int(number):04d}001"
        snap = SourceSnapshot.objects.create(url=f"https://www.dekamer.be/FLWB/PDF/56/{int(number):04d}/{code}.pdf", kind="pdf", sha256=digest, content_sha256=digest,
                                             retrieved_at=datetime(2026, 1, 1, tzinfo=timezone.utc), byte_length=len(raw), origin="offline")
        dossier = Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number=number, title="Wetsontwerp")
        doc = Document.objects.create(dossier=dossier, code_raw=code, body="K", number="001", snapshot=snap, pdf_url=snap.url)
        store_text(doc, snap, extract_blocks(raw))
        self.raw = raw
        return DocumentText.objects.select_related("document__dossier", "snapshot").get(document=doc)


class RecordTests(Stored):
    def test_only_the_first_copy_is_stored_and_the_record_says_so(self):
        text = self.store(DOUBLED)
        self.assertEqual((text.page_count, text.second_copy_page, text.second_copy_note), (3, 4, NOTE))
        self.assertEqual(sorted(set(text.blocks.values_list("page", flat=True))), [1, 2, 3])

    def test_a_whole_text_has_no_note(self):
        text = self.store(ONCE)
        self.assertEqual((text.page_count, text.second_copy_page, text.second_copy_note), (3, None, ""))

    def test_the_document_page_and_the_xml_say_so(self):
        text = self.store(DOUBLED)
        xml, _ = build_xml(text.document, text, {"001": text.page_count})
        self.assertIn(b'pages="3" second-copy-from="4"', xml)
        self.assertNotIn(b'<page n="4"', xml)
        DocumentXml.objects.create(document=text.document, xml=xml.decode(), html=render_html(xml, "/d/56K0007/doc/"), references=[], schema_version="document-3")
        page = self.client.get("/d/56K0007/doc/001/")
        self.assertContains(page, "3 pages")
        self.assertContains(page, "The file holds the document twice from page 4; the second copy is not stored.")

    def test_the_json_entry_and_the_documents_file_name_the_second_copy(self):
        doubled, whole = self.store(DOUBLED), self.store(ONCE, number="8")
        entry = document_entry(doubled.document)["text"]
        self.assertEqual((entry["pages"], entry["second_copy_from_page"], entry["note"]), (3, 4, NOTE))
        self.assertNotIn("second_copy_from_page", document_entry(whole.document)["text"])
        self.assertNotIn("note", document_entry(whole.document)["text"])
        with override_settings(DISCUSSION_SHOWN=True):
            rows = {row["document"]: row for row in rows_of(self.client.get("/downloads/documents.csv"))}
        self.assertEqual([(rows[c]["text_pages"], rows[c]["text_second_copy_from_page"]) for c in ("56K0007001", "56K0008001")], [("3", "4"), ("3", "")])


class ReleasePageTests(ImportBase):
    def test_a_release_says_that_a_second_copy_is_not_stored(self):
        from .test_compare import STAGES, case
        from .test_releases import EXPECT, publish

        c = case(STAGES + EXPECT)
        import_case(c.manifest(), offline=True)
        ReviewItem.objects.filter(status="open").update(status="dismissed", note="generated test document")
        DocumentText.objects.filter(document__number="001").update(second_copy_page=4)
        publish(c)
        entry = next(d for d in Release.objects.get().payload["documents"] if d["number"] == "001")
        self.assertEqual(entry["text"]["second_copy_from_page"], 4)
        self.assertContains(self.client.get("/r/1/d/55K9999/"), "the file holds the document twice from page 4")
        self.assertIn(b"second copy is not stored", self.client.get("/api/v1/releases/1/").content)


class CheckTests(Stored):
    def verdict(self, text):
        with mock.patch.object(outcome, "load_copy", return_value=self.raw):
            return text_rules.verdict(text)

    def test_versions(self):
        self.assertEqual((text_rules.RULES, bounds.BOOKMARKS, parts.PARTS), ("text-rules-0.4-dev1", "bookmarks-0.3", "bookmark-parts-0.2"))
        for kind in ("pdf-text", "version-bounds", "document-parts", "amendment-numbers"):
            self.assertIn("second copy", about.ABOUT[kind]["shares"], kind)
        for kind in ("version-bounds", "document-parts", "amendment-numbers"):  # none of them tests it, or says it was
            self.assertNotIn("confirmed by the check of the text", about.ABOUT[kind]["shares"], kind)

    def test_pdfium_confirms_the_second_copy_and_only_the_first_is_compared(self):
        out = self.verdict(self.store(DOUBLED))
        self.assertEqual(out.verdict, AGREE, out.summary)
        self.assertIn("The file holds the document twice from page 4", out.summary)
        self.assertEqual((out.detail["second_copy_from_page"], out.detail["second_copy_share"], out.methods[1]["answer"]["pages"]), (4, 1.0, 6))
        stored, second = (m["answer"]["characters"] for m in out.methods)
        self.assertEqual(stored, second)

    def test_a_second_copy_the_second_reader_reads_otherwise_is_a_disagreement(self):
        text = self.store(DOUBLED)
        self.raw = pdf([*ONCE, ONCE[0], body(9), ONCE[2]])  # what PDFium reads is not what the first way took as a copy
        out = self.verdict(text)
        self.assertEqual(out.verdict, DISAGREE, out.summary)
        self.assertIn("does not confirm a second copy from page 4", out.summary)

    def test_a_page_count_that_is_not_twice_the_stored_one_is_a_disagreement(self):
        text = self.store(DOUBLED)
        self.raw = pdf([*DOUBLED, body(9)])
        out = self.verdict(text)
        self.assertEqual(out.verdict, DISAGREE, out.summary)
        self.assertIn("7", out.summary)

    def test_a_coded_annex_in_both_copies_is_left_out_of_both(self):
        glyphs = "".join(f"{g:04X}" for g in (90, 47, 4, 381, 396)).encode()
        coded = [sized(50, 80, "Bijlage met de analyse van de gevolgen", 10), b"BT /F2 10 Tf 1 0 0 1 50 700 Tm <%s> Tj ET\n" % glyphs]
        once = [body(1), body(2), coded]
        text = self.store([*once, *once], fonts={"F2": EMBEDDED_CALIBRI})
        self.assertTrue(TextBlock.objects.filter(doc_text=text, role="not-text").exists())
        out = self.verdict(text)
        self.assertEqual(out.verdict, AGREE, out.summary)
        self.assertEqual(out.detail["coded_page_numbers"], [3])

    def test_bookmarks_of_the_second_copy_are_left_out(self):
        marks = [("x(W_MEM)", 0), ("x(W_PRJ)", 2), ("x", 3), ("x(W_MEM)", 3), ("x(W_PRJ)", 5), ("empty", None)]
        self.assertEqual(bounds.first_copy(marks, 6, 4), ([("x(W_MEM)", 0), ("x(W_PRJ)", 2), ("empty", None)], 3))
        self.assertEqual(bounds.first_copy(marks, 6, None), (marks, 6))
        self.assertEqual(bounds.bill_pages(*bounds.first_copy(marks, 6, 4)), (3, 3))


class SecondReaderTests(SimpleTestCase):
    def test_pdfiums_own_test_of_the_two_halves(self):
        other = text_rules.other_text
        half = ["Nr. 1 Art. 5 de dienst mag", "bedrag 12 toezicht"]
        self.assertEqual(other(half, half), "")
        self.assertEqual(other(half, ["Nr. 1 Art. 5 de dienst", "mag bedrag 12 toe\x02zicht"]), "")  # line and page breaks moved
        self.assertIn("letters and figures", other(half, ["Nr. 1 Art. 5 de dienst moet", "bedrag 12 toezicht"]))
        self.assertIn("another order", other(["Nr. 1 Art. 2", "Nr. 2 Art. 1"], ["Nr. 2 Art. 1", "Nr. 1 Art. 2"]))
        self.assertIn("numbers", other(["bedrag 12", "artikel 3"], ["bedrag 1", "artikel 23"]))
        self.assertIn("numbers", other(["bedrag 12", "artikel 3"], ["bedrag 3", "artikel 12"]))  # exchanged between pages


class CommandTests(Base):
    def test_a_doubled_government_bill_is_checked_as_one_document(self):
        self.load(**{"56K0007001": government_bill(twice=True), "56K0007002": amendment_sheet(count=3, twice=True)}, sheets_too=True)
        text = DocumentText.objects.get(document__code_raw="56K0007001")
        self.assertEqual((text.page_count, text.second_copy_page), (7, 8))
        sheet = DocumentText.objects.get(document__code_raw="56K0007002")
        self.assertEqual((sheet.page_count, sheet.second_copy_page), (3, 4))
        call_command("read_discussion", "56", stdout=StringIO())
        self.check()
        bound = self.row("version-bounds", "001")
        answer = self.answers(bound)["bookmarks of the PDF"]
        self.assertEqual((answer["first_page"], answer["last_page"]), (6, 7), bound.summary)
        self.assertEqual(self.row("pdf-text", "001").verdict, AGREE, self.row("pdf-text", "001").summary)
        self.assertEqual(self.row("document-parts", "001").verdict, AGREE, self.row("document-parts", "001").summary)
        self.assertEqual(self.row("amendment-numbers", "002").verdict, AGREE, self.row("amendment-numbers", "002").summary)

    def test_two_amendments_with_one_justification_are_both_stored(self):
        self.load(**{"56K0007002": amendment_sheet(articles=(5, 9), long=True)}, sheets_too=True)
        sheet = DocumentText.objects.get(document__code_raw="56K0007002")
        self.assertEqual((sheet.page_count, sheet.second_copy_page), (2, None))
        self.assertEqual(sorted(sheet.document.amendments.values_list("number", flat=True)), [1, 2])
        self.check()
        self.assertEqual(self.row("amendment-numbers", "002").verdict, AGREE, self.row("amendment-numbers", "002").summary)

    def test_a_wrongly_named_second_copy_is_a_disagreement_of_both_checks(self):
        with mock.patch("legislation.handlers.second_copy", lambda page_count, blocks: 2 if page_count == 2 else None):
            self.load(**{"56K0007002": amendment_sheet(articles=(5, 9), long=True)}, sheets_too=True)
        self.check()
        text_row, numbers_row = self.row("pdf-text", "002"), self.row("amendment-numbers", "002")
        self.assertEqual((text_row.verdict, numbers_row.verdict), (DISAGREE, DISAGREE), (text_row.summary, numbers_row.summary))
        self.assertIn("does not confirm a second copy from page 2", text_row.summary)
        self.assertIn("other amendment headings", numbers_row.summary)


class BulkLogTests(BulkTextBase):
    def test_the_run_log_names_the_second_copy_left_out(self):
        site = Site({7: government_page(7)}, bodies={"56K0007001": government_bill(twice=True), "56K0007004": adopted_text(),
                                                     "56K0007005": pointer_pdf(), "56K0007002": amendment_sheet()})
        self.read_pages(site)
        entries = []
        self.texts(site, log=entries.append)
        messages = {e["code"]: e["message"] for e in entries}
        self.assertIn("the file holds the document twice from page 8; the second copy is not stored", messages["56K0007001"])
        self.assertNotIn("second copy", messages["56K0007004"])
