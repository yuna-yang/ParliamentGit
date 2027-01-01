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
from legislation.discussion import body_blocks, passage_blocks
from legislation.handlers import rebuild_xml, store_text
from legislation.models import ChangeSummary, DocumentXml, Passage, TextBlock, TextStage
from legislation.pdftext import extract_blocks
from legislation.xmldoc import render_html
from releases.datasets import BY_NAME
from releases.export import stage_entry
from releases.frozen import FrozenStage
from sources import archive
from sources.models import Document, Dossier, SourceSnapshot

from .pdf_builder import CODED_FONT, pdf
from .test_pdftext_nottext import DUTCH, FRENCH
from .test_amendment_reader import plain
from .test_discussion import DiscussionBase

REASON = "the font of this passage gives no letters (font Calibri)"
BEFORE = "Artikel 1. Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet."
AFTER = "Art. 2. Deze wet treedt in werking de dag waarop zij in het Belgisch Staatsblad wordt bekendgemaakt."


def coded(x, y) -> bytes:
    return b"BT /F2 10 Tf 1 0 0 1 %d %d Tm <005A002F0004017D018C> Tj ET\n" % (x, 842 - y)


def coded_document(number="001", items=None, pages=None) -> Document:
    """A stored document whose middle passage is in a font that gives no letters, read by the real extractor."""
    raw = pdf(pages or [items or [(50, 100, BEFORE), coded(50, 150), (50, 200, AFTER)]], fonts={"F2": CODED_FONT})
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
        doc = coded_document(items=[(50, 100, BEFORE), coded(50, 150), (50, 200, AFTER), coded(50, 820)])
        table = BY_NAME["paragraphs"]
        names = [c.name for c in table.columns]
        rows = [dict(zip(names, [c.get(block) for c in table.columns])) for block in table.rows(doc.dossier)]
        self.assertEqual([(r["anchor"], r["not_read"], r["page_margin"]) for r in rows if r["role"] == "not-text"],
                         [("p1-2", REASON, ""), ("p1-4", REASON, "yes")])  # the second is a header or footer, no passage
        self.assertEqual([r["text"] for r in rows if r["role"] == "not-text"], ["", ""])
        self.assertEqual({(r["not_read"], r["page_margin"]) for r in rows if r["role"] == "body"}, {("", "")})


class NoticeTests(SimpleTestCase):
    """One notice for areas that follow each other in reading order on a page, across columns and bands."""

    def test_which_areas_share_a_notice(self):
        def nr(anchor, margin=False):
            return f'<not-read id="{anchor}"{" margin=\'yes\'" if margin else ""}>no letters</not-read>'

        def text(anchor):
            return f'<block id="{anchor}" lang="nl"><line>wet</line></block>'

        def band(*columns):
            inner = "".join(f'<column n="{n}">{"".join(c)}</column>' for n, c in enumerate(columns))
            return f'<band columns="{len(columns)}">{inner}</band>'

        pages = [band([text("p1-1"), nr("p1-2")], [nr("p1-3")]),  # the next column goes on with the same notice
                 band([], [nr("p1-4")]) + band([nr("p1-5")], []) + band([text("p1-6")], [nr("p1-7")]) + band([nr("p1-8", margin=True)]),
                 ]
        first = pages[0] + pages[1]
        second = band([nr("p2-1")]) + band([nr("p2-2", margin=True)]) + band([nr("p2-3", margin=True)])
        xml = ('<document xmlns="urn:parliamentgit:document:1" code="56K0007001" dossier="56K7" type-label="x" source-url="https://x.invalid/a.pdf" '
               f'source-sha256="{"0" * 64}" extractor="x" pages="2"><page n="1">{first}</page><page n="2">{second}</page></document>')
        html = render_html(xml.encode(), "/d/56K7/doc/")
        notices = re.findall(r'<p id="(p\d-\d)" class="gap">', html)
        self.assertEqual(notices, ["p1-2", "p1-7", "p1-8", "p2-1", "p2-2"])
        for anchor in ("p1-3", "p1-4", "p1-5", "p2-3"):
            self.assertIn(f'<span id="{anchor}"></span>', html)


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
        self.assertEqual(self.old.unread(), [("p1-2", 1, "und")])
        self.assertEqual(self.new.unread(), [])

    def test_finding_what_could_not_be_read_takes_one_query_however_many_blocks_there_are(self):
        stage = TextStage.objects.select_related("document__text").get(pk=self.old.pk)
        with self.assertNumQueries(1):
            stage.unread("nl")

    def test_counts_beside_an_unread_passage_are_of_what_could_be_read(self):
        third = coded_document("006", items=[(50, 100, BEFORE), (50, 150, "Art. 3. Een bepaling die hier gelezen wordt."), (50, 200, AFTER)])
        stage = TextStage.objects.create(dossier=self.dossier, key="d006", order=2, label="Sent", document=third,
                                         from_anchor="p1-1", to_anchor="p1-3", origin="editor")
        url = reverse("compare", args=[self.dossier.code])
        page = self.client.get(url, {"from": stage.key, "to": self.old.key}).content.decode()
        self.assertIn("In what could be read: 0 paragraphs changed, 0 moved, 0 added, 1 removed", page)
        self.assertIn("may stand in a passage that could not be read", page)
        # the detail of that change says so too, beside "not in the later version"
        query = {"from": stage.key, "to": self.old.key, "lang": "nl", "row": 1, "change": 0}
        detail = self.client.get(reverse("compare-change", args=[self.dossier.code]), query).content.decode()
        self.assertIn("This paragraph is not in the later version", detail)
        self.assertIn("may stand in a passage that could not be read", detail)
        whole = self.client.get(url, {"from": stage.key, "to": self.new.key}).content.decode()
        self.assertNotIn("In what could be read", whole)
        self.assertNotIn("may stand in a passage", whole)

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
        self.assertEqual(entry["not_read"], [{"anchor": "p1-2", "page": 1, "language": "und"}])
        self.assertNotIn("not_read", clean)
        self.assertNotIn("gives no letters", str(entry["text"]))
        self.assertEqual(FrozenStage(entry, None).unread("nl"), [("p1-2", 1, "und")])
        self.assertEqual(FrozenStage(clean, None).unread(), [])


class LanguageTests(TestCase):
    """A version in two columns of which one line of the French column could not be read."""

    def setUp(self):
        dutch = [(50, 100 + 13 * n, line) for n, line in enumerate(DUTCH)]
        french = [(320, 100 + 13 * n, line) for n, line in enumerate(FRENCH)]
        french[3] = coded(320, 139)
        doc = coded_document("001", items=dutch + french)
        blocks = list(doc.text.blocks.filter(role="body"))
        self.stage = TextStage.objects.create(dossier=doc.dossier, key="d001", order=0, label="Introduced", document=doc,
                                              from_anchor=blocks[0].anchor, to_anchor=blocks[-1].anchor, origin="editor")

    def test_the_dutch_version_is_read_whole(self):
        self.assertEqual(self.stage.unread("nl"), [])
        self.assertEqual([language for _, _, language in self.stage.unread("fr")], ["fr"])
        self.assertEqual([language for _, _, language in self.stage.unread()], ["fr"])

    def test_a_release_keeps_the_language_of_what_could_not_be_read(self):
        frozen = FrozenStage(stage_entry(self.stage), None)
        self.assertEqual((frozen.unread("nl"), len(frozen.unread("fr"))), ([], 1))


class MarginTests(TestCase):
    """Two pages of which the first has a footer in a font that gives no letters."""

    def setUp(self):
        pages = [[(50, 100, BEFORE), coded(50, 820)], [(50, 100, AFTER)]]
        self.doc = coded_document("001", pages=pages)
        self.stage = TextStage.objects.create(dossier=self.doc.dossier, key="d001", order=0, label="Introduced", document=self.doc,
                                              from_anchor="p1-1", to_anchor="p2-1", origin="editor")

    def test_the_footer_is_stored_as_not_read_and_marked_as_of_the_margin(self):
        self.assertEqual([(b.anchor, b.role, b.margin) for b in self.doc.text.blocks.all()],
                         [("p1-1", "body", False), ("p1-2", "not-text", True), ("p2-1", "body", False)])

    def test_it_is_no_missing_passage_of_the_text(self):
        self.assertEqual(self.stage.unread(), [])
        self.assertEqual([b.gap_before for b in body_blocks(self.doc.text)], [frozenset(), frozenset()])
        self.assertNotIn("not_read", stage_entry(self.stage))

    def test_the_document_page_says_where_it_stands(self):
        rebuild_xml(self.doc.dossier)
        page = self.client.get(reverse("document", args=[self.doc.dossier.code, self.doc.number])).content.decode()
        self.assertIn("in the top or bottom margin of page 1", page)
        self.assertNotIn("This passage could not be read", page)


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


@override_settings(DISCUSSION_SHOWN=True)
class PassageSideTests(DiscussionBase):
    """Areas that belong to the other language's column, or to a page's margin, are no part of a passage."""

    def test_only_the_areas_of_the_passage_s_language_and_body_are_shown_in_it(self):
        self.load()
        for passage in Passage.objects.filter(language="nl"):
            stored = passage.section.reading.doc_text.blocks
            block = stored.filter(role="body", language="fr", order__gt=passage.from_order, order__lt=passage.to_order).first()
            if block is not None:
                break
        else:
            raise AssertionError("no Dutch passage with a French block inside it")
        for values, shown in (({"language": "fr"}, False), ({"language": "und", "margin": True}, False),
                              ({"language": "nl"}, True), ({"language": "und"}, True)):
            TextBlock.objects.filter(pk=block.pk).update(**{"role": "not-text", "text": REASON, "margin": False} | values)
            self.assertEqual(block.anchor in [b["anchor"] for b in passage_blocks(passage)], shown, values)


def block(anchor, text, language="nl", **more):
    return SimpleNamespace(anchor=anchor, text=text, language=language, role="body", page=1, **more)


class VoteSentenceTests(SimpleTestCase):
    """A sentence left open at the end of a block is not carried on across a passage that could not be read."""

    def test_a_sentence_is_not_joined_across_the_gap(self):
        blocks = [block("p1-1", "Artikel 2 wordt aangenomen met 9 tegen"), block("p1-3", "4 stemmen en 1 onthouding.")]
        whole = reports.block_votes(blocks, 0, len(blocks), set())
        self.assertEqual([v.sentence for v in whole], ["Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding."])
        for language in ("nl", "und"):
            blocks[1].gap_before = frozenset({language})
            self.assertFalse(any("onthouding" in v.sentence for v in reports.block_votes(blocks, 0, len(blocks), set())), language)

    def test_a_gap_in_the_other_column_does_not_cut_a_sentence(self):
        french = block("p1-3", "L'article 2 est adopté.", language="fr", gap_before=frozenset())
        blocks = [block("p1-1", "Artikel 2 wordt aangenomen met 9 tegen"), french,
                  block("p2-1", "4 stemmen en 1 onthouding.", gap_before=frozenset({"fr"}))]
        whole = reports.block_votes(blocks, 0, len(blocks), set())
        self.assertEqual([v.sentence for v in whole], ["Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding."])
        # and a Dutch area that stands before the French block does cut it
        french.gap_before, blocks[2].gap_before = frozenset({"nl"}), frozenset()
        self.assertFalse(any("onthouding" in v.sentence for v in reports.block_votes(blocks, 0, len(blocks), set())))


class AmendmentGapTests(SimpleTestCase):
    def test_an_amendment_with_a_passage_that_could_not_be_read_is_not_read(self):
        sheet = plain()
        gap = SimpleNamespace(text=REASON, anchor="p1-gap", role="not-text", page=1, band=99, column=0, columns=1, x0=76.0, x1=228.0, language="und", margin=False)
        am, = read_sheet(sheet.blocks[:8] + [gap] + sheet.blocks[8:]).amendments
        self.assertTrue(any("could not be read" in issue.message and issue.anchor == "p1-gap" for issue in am.problems), [i.message for i in am.problems])
        self.assertFalse(any(REASON in part.text for part in am.parts))
        clean, = read_sheet(sheet.blocks).amendments
        self.assertEqual(clean.problems, [])

    def test_a_gap_before_the_first_heading_is_noted(self):
        sheet = plain()
        gap = SimpleNamespace(text=REASON, anchor="p1-gap", role="not-text", page=1, band=0, column=0, columns=1, x0=76.0, x1=228.0, language="und", margin=False)
        notes = read_sheet([gap] + sheet.blocks).notes
        self.assertEqual([n.anchor for n in notes], ["p1-gap"])

    def test_a_coded_header_or_footer_leaves_the_sheet_as_it_is(self):
        sheet = plain()
        footer = SimpleNamespace(text=REASON, anchor="p1-gap", role="not-text", page=1, band=99, column=0, columns=1, x0=76.0, x1=228.0,
                                 language="und", margin=True)
        read = read_sheet([footer] + sheet.blocks[:8] + [footer] + sheet.blocks[8:])
        self.assertEqual(([n.anchor for n in read.notes], [am.problems for am in read.amendments]), ([], [[]]))
