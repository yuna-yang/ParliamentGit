"""Every reader of the stored blocks treats a passage that could not be read (role "not-text") as that: shown with its
reason, never as empty text or as words of the document (fix item PDF-6)."""
import re
from datetime import datetime, timezone
from io import StringIO
from types import SimpleNamespace

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from legislation import reports
from legislation.amendments import read_sheet
from legislation.discussion import passage_blocks
from legislation.handlers import rebuild_xml, store_text
from legislation.models import ChangeSummary, DocumentXml, Passage, TextBlock, TextStage
from legislation.pdftext import extract_blocks
from releases.datasets import BY_NAME
from releases.export import stage_entry
from releases.frozen import FrozenStage
from sources import archive
from sources.models import Document, Dossier, SourceSnapshot

from .pdf_builder import CODED_FONT, pdf
from .test_amendment_reader import plain
from .test_discussion import DiscussionBase

REASON = "the font of this passage gives no letters (font Calibri)"
BEFORE = "Artikel 1. Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet."
AFTER = "Art. 2. Deze wet treedt in werking de dag waarop zij in het Belgisch Staatsblad wordt bekendgemaakt."


def coded(x, y) -> bytes:
    return b"BT /F2 10 Tf 1 0 0 1 %d %d Tm <005A002F0004017D018C> Tj ET\n" % (x, 842 - y)


def coded_document(number="001", items=None) -> Document:
    """A stored document whose middle passage is in a font that gives no letters, read by the real extractor."""
    raw = pdf([items or [(50, 100, BEFORE), coded(50, 150), (50, 200, AFTER)]], fonts={"F2": CODED_FONT})
    digest = archive.sha256_hex(raw)
    snap = SourceSnapshot.objects.create(url=f"https://www.dekamer.be/FLWB/PDF/56/0007/56K0007{number}.pdf", kind="pdf", sha256=digest,
                                         content_sha256=digest, retrieved_at=datetime(2026, 1, 1, tzinfo=timezone.utc), byte_length=len(raw), origin="offline")
    dossier, _ = Dossier.objects.get_or_create(jurisdiction="BE", chamber="K", legislature=56, number="7", defaults={"title": "Wetsontwerp"})
    doc = Document.objects.create(dossier=dossier, code_raw=f"56K0007{number}", body="K", number=number, snapshot=snap)
    store_text(doc, snap, extract_blocks(raw))
    return doc


class StoredDocumentTests(TestCase):
    def test_the_stored_blocks_hold_the_reason_and_no_font_code(self):
        doc = coded_document()
        self.assertEqual([(b.anchor, b.role) for b in doc.text.blocks.all()], [("p1-1", "body"), ("p1-2", "not-text"), ("p1-3", "body")])
        self.assertEqual(doc.text.blocks.get(anchor="p1-2").text, REASON)
        self.assertFalse(TextBlock.objects.filter(text__contains="(cid:").exists())

    def test_areas_that_follow_each_other_share_one_notice_across_bands(self):
        doc = coded_document()
        doc.text.blocks.filter(anchor="p1-3").update(role="not-text", text=REASON, band=5)
        rebuild_xml(doc.dossier)
        page = self.client.get(reverse("document", args=[doc.dossier.code, doc.number])).content.decode()
        self.assertEqual(page.count("This passage could not be read"), 1)
        self.assertIn('id="p1-3"', page)

    def test_the_document_page_shows_the_passage_as_not_read_and_offers_no_citation_of_it(self):
        doc = coded_document()
        rebuild_xml(doc.dossier)
        stored = DocumentXml.objects.get(document=doc)
        self.assertIn('<not-read id="p1-2">', stored.xml)
        self.assertNotIn("(cid:", stored.xml + stored.html)
        self.assertRegex(stored.html, r'<p id="p1-2" class="gap">.*could not be read.*gives no letters \(font Calibri\)')
        page = self.client.get(reverse("document", args=[doc.dossier.code, doc.number])).content.decode()
        self.assertIn("could not be read", page)
        self.assertIn("block=p1-1", page)
        self.assertNotIn("block=p1-2", page)
        self.assertEqual(self.client.get(reverse("document-cite", args=[doc.dossier.code, doc.number]), {"block": "p1-2"}).status_code, 404)

    def test_areas_that_follow_each_other_are_one_notice_and_keep_their_anchors(self):
        items = [(50, 100, BEFORE), coded(50, 150), (84, 150, "wet"), coded(104, 150), (50, 200, AFTER)]
        doc = coded_document(items=items)
        roles = [b.role for b in doc.text.blocks.all()]
        self.assertEqual(roles, ["body", "body", "not-text", "not-text", "body"])
        rebuild_xml(doc.dossier)
        html = DocumentXml.objects.get(document=doc).html
        self.assertEqual(html.count("could not be read"), 1)
        for anchor in ("p1-3", "p1-4"):
            self.assertIn(f'id="{anchor}"', html)

    def test_the_search_does_not_find_the_reason_as_words_of_a_document(self):
        coded_document()
        response = self.client.get(reverse("search"), {"q": "gives no letters"})
        self.assertNotIn("#p1-2", response.content.decode())

    def test_the_paragraph_table_gives_the_reason_apart_from_the_text(self):
        doc = coded_document()
        table = BY_NAME["paragraphs"]
        names = [c.name for c in table.columns]
        rows = [dict(zip(names, [c.get(block) for c in table.columns])) for block in table.rows(doc.dossier)]
        self.assertEqual([(r["anchor"], r["role"], r["not_read"]) for r in rows if r["role"] == "not-text"], [("p1-2", "not-text", REASON)])
        self.assertEqual([r["text"] for r in rows if r["role"] == "not-text"], [""])
        self.assertEqual({r["not_read"] for r in rows if r["role"] == "body"}, {""})


class VersionTests(TestCase):
    """Two versions of which one holds a passage that could not be read."""

    def setUp(self):
        self.first = coded_document("001")
        second = coded_document("004", items=[(50, 100, BEFORE), (50, 200, AFTER)])
        self.dossier = self.first.dossier
        self.old = TextStage.objects.create(dossier=self.dossier, key="d001", order=0, label="Introduced", document=self.first,
                                            from_anchor="p1-1", to_anchor="p1-3", origin="editor")
        self.new = TextStage.objects.create(dossier=self.dossier, key="d004", order=1, label="Adopted", document=second,
                                            from_anchor="p1-1", to_anchor="p1-2", origin="editor")

    def test_the_passage_is_no_paragraph_of_the_version_and_is_listed_beside_it(self):
        self.assertEqual([anchor for anchor, _ in self.old.paragraphs("nl")], ["p1-1", "p1-3"])
        self.assertEqual(self.old.unread(), [("p1-2", 1)])
        self.assertEqual(self.new.unread(), [])

    def test_a_comparison_does_not_claim_that_the_versions_are_the_same(self):
        page = self.client.get(reverse("compare", args=[self.dossier.code])).content.decode()
        self.assertNotIn("No difference found between these two versions", page)
        self.assertIn("could not be read", page)
        self.assertIn("No difference found in what could be read", page)
        self.assertIn(f"{reverse('document', args=[self.dossier.code, '001'])}#p1-2", page)
        self.assertNotIn("gives no letters</del>", page)

    def test_no_paragraph_is_counted(self):
        call_command("build_change_summary", "56", stdout=StringIO())
        row = ChangeSummary.objects.get(dossier=self.dossier, language="nl")
        self.assertIn("could be read", row.not_counted)
        self.assertEqual((row.unchanged, row.reworded, row.added, row.removed), (0, 0, 0, 0))

    def test_a_release_holds_the_passage_and_a_release_without_one_is_as_before(self):
        entry, clean = stage_entry(self.old), stage_entry(self.new)
        self.assertEqual(entry["not_read"], [{"anchor": "p1-2", "page": 1}])
        self.assertNotIn("not_read", clean)
        self.assertNotIn("gives no letters", str(entry["text"]))
        self.assertEqual(FrozenStage(entry, None).unread(), [("p1-2", 1)])
        self.assertEqual(FrozenStage(clean, None).unread(), [])


@override_settings(DISCUSSION_SHOWN=True)
class PassageTests(DiscussionBase):
    """A passage under an article heading of which one paragraph could not be read."""

    def make_unread(self):
        self.load()
        for passage in Passage.objects.filter(articles=["2"], section__kind="commentary", language="nl"):
            blocks = passage.section.reading.doc_text.blocks
            block = blocks.filter(role="body", language="nl", order__gt=passage.from_order, order__lte=passage.to_order).first() or blocks.get(order=passage.to_order)
            self.words = " ".join(block.text.split())
            TextBlock.objects.filter(pk=block.pk).update(role="not-text", language="und", text=REASON)
            self.anchor = block.anchor
            return passage
        raise AssertionError("no passage of article 2 in Dutch")

    def test_the_passage_shows_the_gap_and_never_as_its_words(self):
        passage = self.make_unread()
        gap = next(b for b in passage_blocks(passage) if b["anchor"] == self.anchor)
        self.assertEqual((gap["text"], gap["not_read"]), ("", REASON))
        document = passage.section.reading.doc_text.document
        url = reverse("passage", args=[document.dossier.code, document.number, passage.ref])
        page = self.client.get(url).content.decode()
        self.assertIn("could not be read", page)
        self.assertNotIn(self.words[:40], page)
        api = self.client.get(reverse("api-passages", args=[document.dossier.code])).json()
        sent = [b for item in api["results"] for b in item["blocks"] if b["anchor"] == self.anchor]
        self.assertEqual([(b["text"], b["not_read"]) for b in sent], [("", REASON)])
        self.assertTrue(all("not_read" not in b for item in api["results"] for b in item["blocks"] if b["anchor"] != self.anchor))


def block(anchor, text, language="nl", **more):
    return SimpleNamespace(anchor=anchor, text=text, language=language, role="body", page=1, **more)


class VoteSentenceTests(SimpleTestCase):
    """A sentence left open at the end of a block is not carried on across a passage that could not be read."""

    def test_a_sentence_is_not_joined_across_the_gap(self):
        blocks = [block("p1-1", "Artikel 2 wordt aangenomen met 9 tegen"), block("p1-3", "4 stemmen en 1 onthouding.")]
        whole = reports.block_votes(blocks, 0, len(blocks), set())
        self.assertEqual([v.sentence for v in whole], ["Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding."])
        blocks[1].gap_before = True
        self.assertFalse(any("onthouding" in v.sentence for v in reports.block_votes(blocks, 0, len(blocks), set())))


class AmendmentGapTests(SimpleTestCase):
    def test_an_amendment_with_a_passage_that_could_not_be_read_is_not_read(self):
        sheet = plain()
        gap = SimpleNamespace(text=REASON, anchor="p1-gap", role="not-text", page=1, band=99, column=0, columns=1, x0=76.0, x1=228.0, language="und")
        am, = read_sheet(sheet.blocks[:8] + [gap] + sheet.blocks[8:]).amendments
        self.assertTrue(any("could not be read" in issue.message and issue.anchor == "p1-gap" for issue in am.problems), [i.message for i in am.problems])
        self.assertFalse(any(REASON in part.text for part in am.parts))
        clean, = read_sheet(sheet.blocks).amendments
        self.assertEqual(clean.problems, [])

    def test_a_gap_before_the_first_heading_is_noted(self):
        sheet = plain()
        gap = SimpleNamespace(text=REASON, anchor="p1-gap", role="not-text", page=1, band=0, column=0, columns=1, x0=76.0, x1=228.0, language="und")
        notes = read_sheet([gap] + sheet.blocks).notes
        self.assertEqual([n.anchor for n in notes], ["p1-gap"])
