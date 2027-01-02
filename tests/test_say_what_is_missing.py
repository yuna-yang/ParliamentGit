"""What a page must say beside true data so that its silence does not mislead: the printed status, the day the data was
read, a text that is not stored, a file a second program read differently (launch review, 2 January 2027)."""
from datetime import datetime, timezone

from django.utils.timezone import localtime, now

from crosscheck.models import CrossCheck
from legislation.models import DocumentText
from reader.changes import coverage
from sources.models import Document, Dossier

from .test_change_overview import Base, block


class SayWhatIsMissingTests(Base):
    def setUp(self):
        super().setUp()
        self.three_dossiers()
        self.build()

    def page(self, address: str) -> str:
        return " ".join(self.client.get(address).content.decode().split())

    def test_the_printed_status_stands_before_the_dates_with_its_meaning(self):
        for labels, shown in ((["INGETROKKEN KAMER"], '<span lang="nl">INGETROKKEN KAMER</span> (withdrawn, Chamber)'),
                              (["AANGENOMEN KAMER", "BEEINDIGD SENAAT"], '(adopted, Chamber), <span lang="nl">BEEINDIGD SENAAT</span> (ended, Senate)'),
                              (["BEEINDIGDKAMER"], "(ended, Chamber)"),
                              (["IETS ANDERS"], '<span lang="nl">IETS ANDERS</span>, as read on'),
                              ([], "prints no status for this dossier")):
            with self.subTest(labels=labels):
                Dossier.objects.filter(number="7").update(status_labels=labels)
                text = self.page("/d/56K7/")
                self.assertIn(shown, text)
                self.assertLess(text.index('id="status"'), text.index("Dates listed on the dossier page"))

    def test_the_day_the_pages_were_read(self):
        today = localtime(Dossier.objects.get(number="7").latest_snapshot.retrieved_at)
        self.assertIn(f"site on {today.day} {today:%B %Y}; what the Chamber published later may be missing", self.page("/about/"))
        Dossier.objects.update(page_checked_at=datetime(2026, 12, 24, 12, tzinfo=timezone.utc))
        addresses = ("/", "/about/", "/overview/56/", "/downloads/")
        for address in addresses:
            self.assertIn("read from the Chamber's site on 24 December 2026;", self.page(address), address)
        # A later comparison that found one page unchanged is a reading of that page.
        Dossier.objects.filter(number="7").update(page_checked_at=datetime(2027, 1, 5, 12, tzinfo=timezone.utc))
        for address in addresses:
            self.assertIn("between 24 December 2026 and 5 January 2027;", self.page(address), address)

    def test_a_main_document_without_stored_text_is_not_called_a_text_without_a_version(self):
        from legislation.models import ChangeSummary, TextStage

        dossier = Dossier.objects.get(number="7")
        main = dossier.documents.get(is_main=True)
        other = TextStage.objects.filter(dossier=dossier).order_by("order").first()
        ChangeSummary.objects.filter(dossier=dossier).delete()
        later = dossier.documents.exclude(pk=main.pk).filter(text__isnull=False).first()
        TextStage.objects.filter(pk=other.pk).update(document=later)
        self.assertIn("in which no version of the text was located", block(self.client.get("/d/56K7/")))
        self.assertEqual({f["key"]: f["value"] for f in coverage(56)}["main_not_stored"], 0)
        DocumentText.objects.filter(document=main).delete()
        Document.objects.filter(pk=main.pk).update(size_kb=9000)
        text = block(self.client.get("/d/56K7/"))
        self.assertIn("whose text is not stored here", text)
        self.assertNotIn("no version of the text was located", text)
        self.assertIn("larger than this site reads (9000 kB)", self.page("/d/56K7/doc/001/"))
        self.assertIn("text not stored here", self.page("/d/56K7/"))
        figures = {f["key"]: f["value"] for f in coverage(56)}
        self.assertEqual((figures["main_not_stored"], figures["documents_too_large"]), (1, 1))

    def test_a_document_read_differently_says_so_where_it_is_read(self):
        dossier = Dossier.objects.get(number="7")
        main = dossier.documents.get(is_main=True)
        self.assertNotIn("second-reading", self.page("/d/56K7/doc/001/"))
        CrossCheck.objects.filter(document=main, kind="pdf-text").delete()
        CrossCheck.objects.create(dossier=dossier, document=main, kind="pdf-text", key="001", verdict="disagree", summary="", measure=1353, methods=[],
                                  detail={"pages_differing": 12, "only_second": 1353, "only_stored": 0}, input_digest="0" * 64, computed_at=now())
        text = self.page("/d/56K7/doc/001/")
        self.assertIn("differently on 12 of its", text)
        self.assertIn("1353 letters or digits stand only in its reading, 0 only in the text below", text)
        text = self.page("/d/56K7/compare/")
        self.assertIn("read the PDF of this document differently on 12 of its pages", text)
        self.assertLess(text.index('id="cross-check"'), text.index('id="compare-result"'))

    def test_no_page_names_a_command(self):
        for address in ("/overview/56/", "/sittings/56/", "/d/56K7/"):
            self.assertNotRegex(self.page(address), r"manage\.py|import_votes|import_amendments|build_change_summary")
