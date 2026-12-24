from io import StringIO

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase

from legislation.models import DocumentText, TextBlock
from legislation.pdftext import PdfTextError, detect_language, extract_blocks, flow
from sources.importer import ImportErrorReport, import_case
from sources.models import SourceSnapshot

from .fiche_builder import fiche
from .pdf_builder import pdf, two_columns
from .test_import_and_reader import CaseDir, ImportBase

FR = ["N° 1 de M. Dupont", "Article unique", "Compléter l'article unique par un alinéa rédigé",
      "comme suit: le texte est celui qui est dans la loi", "et il est iden-", "tique au projet."]
NL = ["Nr. 1 van de heer Dupont", "Enig artikel", "Het enige artikel aanvullen met een lid, luidende:",
      "de tekst is die van het ontwerp en wordt niet gewijzigd."]
SHEET = pdf([two_columns(FR, NL, gap_after=(0, 1)) + [(200, 320, "Jean Dupont (Parti)"), (48, 36, "DOC 55 9999/003"), (300, 800, "KAMER")],
             [(50, 120, "Une seule colonne de texte qui est dans la langue de la page et que le lecteur lit."),
              (50, 133, "Elle continue sur une ligne qui est encore dans la même langue pour le test.")]])


class ExtractionTests(SimpleTestCase):
    def test_columns_languages_paragraphs_and_running_text(self):
        pages, blocks = extract_blocks(SHEET)
        self.assertEqual(pages, 2)
        body = [b for b in blocks if b.role == "body" and b.page == 1]
        self.assertEqual([(b.column, b.language, b.text.split("\n")[0]) for b in body[:4]],
                         [(0, "fr", "N° 1 de M. Dupont"), (1, "nl", "Nr. 1 van de heer Dupont"),
                          (0, "fr", "Article unique"), (1, "nl", "Enig artikel")])
        self.assertEqual(len(body[4].text.split("\n")), 4)  # the two columns were not interleaved
        self.assertEqual((body[-1].columns, body[-1].language, body[-1].text), (1, "und", "Jean Dupont (Parti)"))
        self.assertEqual(sorted(b.text for b in blocks if b.role == "running"), ["DOC 55 9999/003", "KAMER"])
        single = [b for b in blocks if b.page == 2 and b.role == "body"]
        self.assertEqual((len(single), single[0].columns, single[0].language), (1, 1, "fr"))

    def test_control_characters_never_reach_the_stored_text(self):
        """A font can map a glyph to NUL; PostgreSQL refuses it in text and XML cannot hold it."""
        from unittest import mock

        import pdfplumber.page

        real = pdfplumber.page.Page.extract_words

        def with_controls(page, **kw):
            words = real(page, **kw)
            words[0]["text"] = "\x00" + words[0]["text"] + "\x0b"
            return words + [dict(words[0], text="\x00\x1f", x0=words[0]["x1"] + 3, x1=words[0]["x1"] + 9)]  # a word of nothing else

        raw = pdf([two_columns(["Article 1er", "La loi entre en vigueur."], ["Artikel 1", "De wet treedt in werking."])])
        with mock.patch.object(pdfplumber.page.Page, "extract_words", with_controls):
            _, dirty = extract_blocks(raw)
        _, clean = extract_blocks(raw)
        self.assertEqual([b.text for b in dirty], [b.text for b in clean])
        self.assertFalse(any(ord(ch) < 32 and ch != "\n" for b in dirty for ch in b.text))

    def test_three_columns(self):
        rows = [("L'article est complété par", "Het artikel wordt met een lid", "Der Artikel wird durch einen"),
                ("un alinéa qui est rédigé dans", "aangevuld dat is opgesteld in", "Absatz mit dem Wortlaut und"),
                ("les termes que le Sénat a pris.", "de woorden die de Senaat nam.", "ist von dem Senat ergänzt.")]
        lines = [(x, 120 + 13 * i, t) for i, row in enumerate(rows) for x, t in zip((50, 225, 400), row)]
        _, blocks = extract_blocks(pdf([lines]))
        self.assertEqual([(b.column, b.columns, b.language) for b in blocks], [(0, 3, "fr"), (1, 3, "nl"), (2, 3, "de")])

    def test_language_and_flow_helpers(self):
        self.assertEqual(detect_language("Jean Dupont"), "und")
        self.assertEqual(detect_language("De tekst van het ontwerp wordt niet gewijzigd"), "nl")
        self.assertEqual(flow("il est iden-\ntique au\nprojet"), "il est iden-tique au projet")

    def test_unreadable_pdfs_are_refused(self):
        with self.assertRaisesMessage(PdfTextError, "cannot read PDF"):
            extract_blocks(b"%PDF-1.4 garbage")
        with self.assertRaisesMessage(PdfTextError, "no text layer"):
            extract_blocks(pdf([[]]))


PDF_SOURCE = """
[[source]]
kind = "pdf"
document = "{number}"
url = "https://www.dekamer.be/FLWB/PDF/55/9999/55K9999{in_url}.pdf"
file = "sheet.pdf"
retrieved_at = 2026-12-02T10:00:00Z
"""
EXPECT = """
[expect]
chamber_document_count = 3
[[expect.text]]
document = "003"
page = 1
language = "nl"
contains = "{needle}"
"""


def case_with_pdf(raw=SHEET, number="003", in_url="003", needle="Enig artikel"):
    case = CaseDir(fiche(), PDF_SOURCE.format(number=number, in_url=in_url) + EXPECT.format(needle=needle))
    (case.root / "sheet.pdf").write_bytes(raw)
    return case


class PdfImportTests(ImportBase):
    def test_import_stores_blocks_with_anchors_and_is_idempotent(self):
        case = case_with_pdf()
        import_case(case.manifest(), offline=True)
        text = DocumentText.objects.get()
        self.assertEqual((text.document.code_raw, text.page_count, text.snapshot.kind), ("55K9999003", 2, "pdf"))
        anchors = list(text.blocks.values_list("anchor", flat=True))
        self.assertEqual(anchors[0], "p1-1")
        self.assertEqual(len(anchors), len(set(anchors)))
        before = TextBlock.objects.count()
        result = import_case(case.manifest(), offline=True)
        self.assertEqual((result.snapshots_reused, TextBlock.objects.count(), DocumentText.objects.count()), (2, before, 1))
        out = StringIO()
        call_command("check_case", str(case.manifest_path), stdout=out)
        self.assertIn("all expectations met", out.getvalue())

    def test_passage_in_the_wrong_language_column_fails_the_check(self):
        case = case_with_pdf(needle="Article unique")  # French text expected in the Dutch column
        import_case(case.manifest(), offline=True)
        with self.assertRaisesMessage(CommandError, "not found in document 003 page 1 (nl)"):
            call_command("check_case", str(case.manifest_path))

    def test_pdf_for_unlisted_document_or_other_address_changes_nothing(self):
        for kw, message in (({"number": "007", "in_url": "007"}, "lists no document 007"),
                            ({"number": "003", "in_url": "002"}, "different address")):
            with self.assertRaisesMessage(ImportErrorReport, message):
                import_case(case_with_pdf(**kw).manifest(), offline=True)
        self.assertEqual(DocumentText.objects.count(), 0)
        from sources.models import Dossier
        self.assertEqual(Dossier.objects.count(), 0)  # the dossier page of the same run was rolled back too
        self.assertGreater(SourceSnapshot.objects.count(), 0)  # evidence stays

    def test_not_a_pdf_and_scanned_pdf(self):
        with self.assertRaisesMessage(ImportErrorReport, "not a PDF"):
            import_case(case_with_pdf(raw=b"<html>blocked</html>").manifest(), offline=True)
        with self.assertRaisesMessage(ImportErrorReport, "no text layer"):
            import_case(case_with_pdf(raw=pdf([[]])).manifest(), offline=True)

    def test_document_page(self):
        import_case(case_with_pdf().manifest(), offline=True)
        html = self.client.get("/d/55K9999/doc/003/").content.decode()
        for part in ('id="p1-1"', 'lang="fr"', 'lang="nl"', "Nr. 1 van de heer Dupont", "Page 2", "The PDF is the authority"):
            self.assertIn(part, html)
        self.assertNotIn("DOC 55 9999/003", html)  # running header is not body text
        self.assertContains(self.client.get("/d/55K9999/"), "read the text")
        self.assertContains(self.client.get("/d/55K9999/doc/002/"), "has not been imported")
        self.assertEqual(self.client.get("/d/55K9999/doc/009/").status_code, 404)
