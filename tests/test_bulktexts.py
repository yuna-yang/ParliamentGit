import json
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.db import DataError, InterfaceError, OperationalError
from django.test import override_settings

from legislation import bulktexts
from legislation.bulktexts import import_texts, version_documents
from legislation.models import DocumentText, DocumentXml
from legislation.xmldoc import XmlBuildError
from sources.bulk import import_legislature
from sources.fetch import Fetched, FetchError, FetchPolicy, FetchTooLarge
from sources.importer import import_case
from sources.models import Document, Dossier, ImportRun, ReviewItem, SourceSnapshot

from .fiche_builder import fiche, sub_doc
from .pdf_builder import pdf, two_columns
from .test_compare import case as compare_case
from .test_import_and_reader import ImportBase

UNOPENED_WORDING = "cannot be opened here"
MOVED = [("002", "AMENDEMENT"), ("003", "VERSLAG"), ("004", "AANGENOMEN TEKST"), ("005", "ARTIKELEN BIJ 1E STEMMING AANGENOMEN")]


def page(number: int, kinds=MOVED, leg="56", **sub) -> bytes:
    dossier = f"{number:04d}"
    return fiche(code=f"{leg}K{dossier}", dossier=dossier, leg=leg, title=f"Wetsvoorstel nummer {number}",
                 subdocs=[sub_doc(num, kind, "04/04/2025", "05/04/2025", dossier=dossier, leg=leg, **sub) for num, kind in kinds])


def text_pdf(words="eerste") -> bytes:
    return pdf([two_columns(["Article 1er", f"La loi règle une matière {words}."],
                            ["Artikel 1", f"Deze wet regelt een aangelegenheid {words}."])])


class Site:
    """Stands in for the official site: dossier pages by number and a PDF for every document, with optional trouble."""

    def __init__(self, pages: dict, bodies=None, broken=(), interrupt=(), oversize=()):
        self.pages, self.bodies, self.broken, self.interrupt, self.oversize = pages, bodies or {}, set(broken), set(interrupt), set(oversize)
        self.requested, self.policies = [], []

    def __call__(self, url, policy=None):
        name = url.rsplit("/", 1)[1].split(".")[0]  # 56K0007 for a page, 56K0007004 for a PDF
        self.requested.append(name)
        self.policies.append(policy)
        if name in self.interrupt:
            raise KeyboardInterrupt
        if name in self.broken:
            raise FetchError(f"{url}: TimeoutError: timed out")
        if name in self.oversize:
            raise FetchTooLarge(f"{url}: response of 99999999 bytes exceeds the limit")
        if url.endswith(".html"):
            number = int(name.split("K")[1])
            if number not in self.pages:
                raise FetchError(f"{url}: HTTP 404 Not Found", status=404)
            return Fetched(body=self.pages[number], content_type="text/html", charset="iso-8859-1", final_url=url)
        return Fetched(body=self.bodies.get(name, text_pdf(name)), content_type="application/pdf", charset=None, final_url=url)

    def pdfs(self):
        return [name for name in self.requested if len(name) > 7]


def policy(max_bytes=10**7):
    return FetchPolicy(allowed_hosts=("www.dekamer.be",), max_bytes=max_bytes, timeout=5, min_interval=0.0, user_agent="test")


class BulkTextBase(ImportBase):
    def setUp(self):
        super().setUp()
        ov = override_settings(BASE_DIR=self.archive_dir)  # no test looks at the repository's manifests/ folder
        ov.enable()
        self.addCleanup(ov.disable)

    def read_pages(self, site, last=20, **kw):
        options = dict(refresh_days=0, stop_after_missing=0, stop_after_failures=0, policy=policy()) | kw
        with mock.patch("sources.importer.fetch", site):
            return import_legislature(56, 1, last, **options)

    def texts(self, site, **kw):
        with mock.patch("sources.importer.fetch", site):
            return import_texts(56, **({"policy": policy()} | kw))


class BulkTextTests(BulkTextBase):
    def test_main_document_and_adopted_texts_are_stored_and_nothing_else_is_requested(self):
        site = Site({7: page(7), 8: page(8, kinds=[("002", "AMENDEMENT")]), 9: page(9, kinds=[])})
        self.read_pages(site)
        runs = ImportRun.objects.count()
        entries = []
        mine = policy()
        report = self.texts(site, log=entries.append, policy=mine)
        self.assertEqual(site.pdfs(), ["56K0007001", "56K0007004", "56K0007005"])  # not the amendment sheet, not the report, not 8 or 9
        self.assertEqual((report.counts["stored"], report.dossiers, report.stopped), (3, 1, ""))
        self.assertTrue(all(p is mine for p in site.policies[-3:]), "one fetch policy for the run, so the pause holds")
        doc = Document.objects.get(code_raw="56K0007004")
        self.assertEqual((doc.text.page_count, doc.text.snapshot.kind, doc.text.snapshot.origin), (1, "pdf", "live"))
        self.assertIn("Deze wet regelt", " ".join(b.text for b in doc.text.blocks.all()))
        self.assertEqual(DocumentXml.objects.filter(document__dossier__number="7").count(), 3)
        self.assertEqual(ImportRun.objects.count(), runs, "a text is not an import of the dossier")
        self.assertEqual([e["code"] for e in entries], ["56K0007001", "56K0007004", "56K0007005"])
        self.assertTrue(all(e["requested"] and e["at"] for e in entries))
        page_html = self.client.get("/d/56K7/").content.decode()
        self.assertEqual(page_html.count("read the text"), 3)
        self.assertContains(self.client.get("/d/56K7/doc/004/"), "Deze wet regelt")

    def test_version_documents_follow_the_printed_labels(self):
        self.read_pages(Site({7: page(7), 8: page(8, kinds=[("002", "Aangenomen tekst")]), 9: page(9, kinds=[("002", "VERSLAG")])}))
        numbers = lambda n: [d.number for d in version_documents(Dossier.objects.prefetch_related("documents").get(number=str(n)))]  # noqa: E731
        self.assertEqual((numbers(7), numbers(8), numbers(9)), (["001", "004", "005"], ["001", "002"], []))

    def test_senate_documents_are_never_requested(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        dossier = Dossier.objects.get(number="7")
        Document.objects.create(dossier=dossier, code_raw="56S0002002", body="S", number="002", type_label="AANGENOMEN TEKST",
                                pdf_url="https://www.dekamer.be/FLWB/PDF/56/0007/56S0002002.pdf", snapshot=dossier.latest_snapshot)
        self.texts(site)
        self.assertEqual(site.pdfs(), ["56K0007001", "56K0007004", "56K0007005"])

    def test_second_run_requests_nothing(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        before = list(site.requested)
        report = self.texts(site)
        self.assertEqual((site.requested, report.counts["fresh"], report.counts["stored"]), (before, 3, 0))

    def test_text_made_from_another_address_is_obtained_again(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        moved = "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007009.pdf"
        Document.objects.filter(code_raw="56K0007004").update(pdf_url=moved)
        report = self.texts(site)
        self.assertEqual((site.pdfs()[-1], report.counts["stored"], report.counts["fresh"]), ("56K0007009", 1, 2))
        self.assertEqual(Document.objects.get(code_raw="56K0007004").text.snapshot.url, moved)

    def test_new_extractor_version_rebuilds_from_the_archive_without_a_request(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        DocumentText.objects.update(extractor_version="older")
        before = list(site.requested)
        entries = []
        report = self.texts(site, log=entries.append)
        self.assertEqual((site.requested, report.counts["stored"]), (before, 3))
        self.assertEqual({e["requested"] for e in entries}, {False})
        self.assertFalse(DocumentText.objects.filter(extractor_version="older").exists())
        self.assertEqual(SourceSnapshot.objects.filter(kind="pdf").count(), 3)
        self.assertEqual(entries[0]["message"].split("; ")[0], "from the archive")  # then: why no version of the text was found

    def test_unreadable_pdf_is_kept_as_evidence_and_the_others_are_stored(self):
        blank = pdf([[(50, 100, "x")]])  # a PDF without usable text, as a scan would be
        site = Site({7: page(7)}, bodies={"56K0007004": blank})
        self.read_pages(site)
        report = self.texts(site)
        self.assertEqual((report.counts["stored"], report.counts["unreadable"]), (2, 1))
        self.assertEqual(report.problems[0][:2], ("56K0007004", "unreadable"))
        self.assertIn("no text layer", report.problems[0][2])
        self.assertTrue(SourceSnapshot.objects.filter(url__endswith="56K0007004.pdf").exists())
        self.assertFalse(DocumentText.objects.filter(document__number="004").exists())
        self.assertEqual(DocumentXml.objects.count(), 2)

    def test_scans_already_archived_are_not_requested_again_and_never_stop_the_run(self):
        blank = pdf([[(50, 100, "x")]])
        site = Site({n: page(n) for n in (1, 2, 3)}, bodies={f"56K000{n}00{d}": blank for n in (1, 2, 3) for d in (1, 4, 5)})
        self.read_pages(site)
        report = self.texts(site, stop_after_not_pdf=2, stop_after_failures=2)
        self.assertEqual((report.counts["unreadable"], report.stopped), (9, ""), "nine scans in a row are not a site in trouble")
        del site.requested[:]
        report = self.texts(site, stop_after_not_pdf=2)
        self.assertEqual((site.requested, report.counts["unreadable"], report.stopped), ([], 9, ""))

    def test_damaged_archived_pdf_is_asked_for_again_only_on_request(self):
        whole = text_pdf("heel")
        site = Site({7: page(7)}, bodies={"56K0007004": whole[: len(whole) // 2]})
        self.read_pages(site)
        self.assertEqual(self.texts(site).counts["unreadable"], 1)
        site.bodies.clear()
        del site.requested[:]
        self.assertEqual((self.texts(site).counts["unreadable"], site.requested), (1, []))
        entries = []
        report = self.texts(site, refetch_unreadable=True, log=entries.append)
        self.assertEqual((site.requested, report.counts["stored"], report.counts["fresh"]), (["56K0007004"], 1, 2))
        self.assertTrue(DocumentText.objects.filter(document__number="004").exists())

    def test_one_document_is_one_transaction(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        DocumentText.objects.filter(document__number="004").update(extractor_version="older")
        from legislation.handlers import rebuild_xml as real

        def rebuild_then_fail(dossier):
            real(dossier)  # the new text and XML are written, then the build of the XML fails
            raise XmlBuildError("XML does not follow the document schema")

        with mock.patch("legislation.bulktexts.rebuild_xml", rebuild_then_fail):
            report = self.texts(site)
        self.assertEqual((report.counts["unreadable"], report.counts["fresh"], report.stopped), (1, 2, ""))
        self.assertEqual(report.problems[0][2], "56K0007004: XML does not follow the document schema")
        self.assertEqual(DocumentText.objects.get(document__number="004").extractor_version, "older", "the write was rolled back")
        self.assertEqual(DocumentXml.objects.count(), 3)

    def test_database_refusing_one_text_is_one_unreadable_document(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        from legislation.handlers import store_text as real

        def refuse_004(doc, snapshot, parsed):
            if doc.number == "004":
                raise DataError("value too long")
            return real(doc, snapshot, parsed)

        with mock.patch("legislation.bulktexts.store_text", refuse_004):
            report = self.texts(site)
        self.assertEqual((report.counts["unreadable"], report.counts["stored"], report.stopped), (1, 2, ""))
        self.assertIn("the database refused this document's text", report.problems[0][2])

    def test_answer_that_is_not_a_pdf_is_asked_again_next_time(self):
        site = Site({7: page(7)}, bodies={"56K0007004": b"<html><body>Onderhoud</body></html>"})
        self.read_pages(site)
        report = self.texts(site)
        self.assertEqual((report.counts["not-pdf"], report.counts["unreadable"], report.problems[0][:2]), (1, 0, ("56K0007004", "not-pdf")))
        site.bodies.clear()
        del site.requested[:]
        report = self.texts(site)
        self.assertEqual((site.requested, report.counts["stored"], report.counts["fresh"]), (["56K0007004"], 1, 2))
        self.assertEqual(SourceSnapshot.objects.filter(url__endswith="56K0007004.pdf").count(), 2, "the first answer stays as evidence")

    def test_site_that_answers_with_something_else_stops_the_run(self):
        site = Site({n: page(n) for n in (1, 2, 3)})
        self.read_pages(site)
        site.bodies = {f"56K000{n}00{d}": b"<html>Onderhoud</html>" for n in (1, 2, 3) for d in (1, 4, 5)}
        report = self.texts(site, stop_after_not_pdf=4)
        self.assertEqual((len(site.pdfs()), report.counts["not-pdf"]), (4, 4))
        self.assertIn("something else", report.stopped)
        self.assertEqual(SourceSnapshot.objects.filter(kind="pdf").count(), 4, "each answer is kept as evidence")

    def test_one_failure_does_not_stop_the_run(self):
        site = Site({n: page(n) for n in (1, 2, 3)}, broken={"56K0001004"})
        self.read_pages(site)
        report = self.texts(site, stop_after_failures=2)
        self.assertEqual((report.counts["failed"], report.counts["stored"], report.stopped), (1, 8, ""))
        self.assertEqual(report.problems[0][:2], ("56K0001004", "failed"))

    def test_repeated_failures_stop_the_run_instead_of_hammering_the_site(self):
        site = Site({n: page(n) for n in (1, 2, 3)}, broken={"56K0001001", "56K0001004"})
        self.read_pages(site)
        report = self.texts(site, stop_after_failures=2)
        self.assertEqual((site.pdfs(), report.counts["failed"]), (["56K0001001", "56K0001004"], 2))
        self.assertIn("in a row failed", report.stopped)

    def test_a_row_is_broken_by_an_answer_and_zero_disables_a_rule(self):
        site = Site({n: page(n) for n in (1, 2, 3)}, broken={"56K0001001", "56K0001005", "56K0002004"})
        self.read_pages(site)
        report = self.texts(site, stop_after_failures=2)  # failed, stored, failed, stored, failed, ...: never two in a row
        self.assertEqual((report.counts["failed"], report.counts["stored"], report.stopped), (3, 6, ""))
        site = Site({n: page(n) for n in (4, 5)}, bodies={"56K0004001": b"<html>x</html>", "56K0004005": b"<html>y</html>"})
        self.read_pages(site, last=5)
        report = self.texts(site, first=4, stop_after_not_pdf=2)
        self.assertEqual((report.counts["not-pdf"], report.counts["stored"], report.stopped), (2, 4, ""))

    def test_zero_disables_each_stop_rule(self):
        names = [f"56K000{n}00{d}" for n in (1, 2) for d in (1, 4, 5)]
        site = Site({1: page(1), 2: page(2)}, broken=set(names))
        self.read_pages(site)
        report = self.texts(site, stop_after_failures=0)
        self.assertEqual((site.pdfs(), report.counts["failed"], report.stopped), (names, 6, ""))
        site.broken, site.bodies = set(), {name: b"<html>Onderhoud</html>" for name in names}
        del site.requested[:]
        report = self.texts(site, stop_after_not_pdf=0)
        self.assertEqual((site.pdfs(), report.counts["not-pdf"], report.stopped), (names, 6, ""))

    def test_documents_that_needed_no_request_neither_break_nor_make_a_row_of_failures(self):
        site = Site({n: page(n) for n in (1, 2, 3)})
        self.read_pages(site)
        self.texts(site, first=2, last=2)
        site.broken = {"56K0001005", "56K0003001"}
        report = self.texts(site, stop_after_failures=2)  # stored, stored, failed, fresh x 3, failed: two requests in a row failed
        self.assertEqual((report.counts["stored"], report.counts["failed"], report.counts["fresh"]), (2, 2, 3))
        self.assertIn("in a row failed", report.stopped)

    def test_too_large_documents_are_not_requested(self):
        site = Site({7: page(7, size=50)})  # the builder lists the main document as 173 kB
        self.read_pages(site)
        report = self.texts(site, policy=policy(max_bytes=100 * 1024))
        self.assertEqual((site.pdfs(), report.counts["too-large"], report.counts["stored"]), (["56K0007004", "56K0007005"], 1, 2))
        self.assertEqual(report.problems, [])

    def test_response_larger_than_listed_is_too_large_not_a_failure(self):
        site = Site({7: page(7)}, oversize={"56K0007001", "56K0007004", "56K0007005"})
        self.read_pages(site)
        report = self.texts(site, stop_after_failures=1)
        self.assertEqual((report.counts["too-large"], report.counts["failed"], report.stopped), (3, 0, ""))

    def test_document_without_a_file_is_reported_and_not_requested(self):
        site = Site({7: page(7, kinds=[("002", "AANGENOMEN TEKST")], pdf=False)})
        self.read_pages(site)
        report = self.texts(site)
        self.assertEqual((site.pdfs(), report.counts["no-file"], report.counts["stored"]), (["56K0007001"], 1, 1))

    def test_dossier_from_a_case_file_is_left_alone(self):
        site = Site({7: page(7), 8: page(8)})
        self.read_pages(site)
        ImportRun.objects.create(case_code="56K7", started_at=Dossier.objects.get(number="7").last_run.started_at, origin="offline",
                                 parser_versions={"dossier-fiche": "x", "pdf": "y"})
        report = self.texts(site)
        self.assertEqual((site.pdfs(), report.curated, report.dossiers), (["56K0008001", "56K0008004", "56K0008005"], 1, 1))
        with mock.patch("sources.bulk.has_case_file", lambda code: code == "56K8"):  # a file in manifests/
            DocumentText.objects.all().delete()
            report = self.texts(site)
        self.assertEqual((report.curated, report.dossiers, DocumentText.objects.count()), (2, 0, 0))

    def test_editor_import_arriving_during_the_download_wins(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        real = bulktexts._parse_pdf

        def parse_and_meanwhile(raw, spec, snapshot, manifest):
            ImportRun.objects.create(case_code="56K7", started_at=snapshot.retrieved_at, origin="offline",
                                     parser_versions={"dossier-fiche": "x", "pdf": "y"})
            return real(raw, spec, snapshot, manifest)

        with mock.patch("legislation.bulktexts._parse_pdf", parse_and_meanwhile):
            report = self.texts(site)
        self.assertEqual((report.counts["skipped"], site.pdfs()), (3, ["56K0007001"]))  # the dossier is then an editor's: the rest is not requested
        self.assertFalse(DocumentText.objects.exists())

    def test_document_whose_address_changed_during_the_download_is_skipped(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        real = bulktexts._parse_pdf

        def parse_and_meanwhile(raw, spec, snapshot, manifest):
            if spec.document == "004":
                Document.objects.filter(code_raw="56K0007004").update(pdf_url="https://www.dekamer.be/FLWB/PDF/56/0007/other.pdf")
            return real(raw, spec, snapshot, manifest)

        with mock.patch("legislation.bulktexts._parse_pdf", parse_and_meanwhile):
            report = self.texts(site)
        self.assertEqual((report.counts["skipped"], report.counts["stored"]), (1, 2))
        self.assertFalse(DocumentText.objects.filter(document__number="004").exists())

    def test_case_import_removes_bulk_texts_the_case_file_does_not_name(self):
        from .test_compare import case as compare_case
        from sources.importer import import_case

        case = compare_case()
        manifest = case.manifest()
        import_case(manifest, offline=True)
        named = {s.document for s in manifest.sources if s.kind == "pdf"}
        dossier = Dossier.objects.get()
        extra = Document.objects.create(dossier=dossier, code_raw="55K9999099", body="K", number="099", type_label="AANGENOMEN TEKST",
                                        snapshot=dossier.latest_snapshot)
        DocumentText.objects.create(document=extra, snapshot=dossier.latest_snapshot, page_count=1, extractor_version="bulk")
        import_case(manifest, offline=True)
        self.assertEqual(set(DocumentText.objects.values_list("document__number", flat=True)), named)

    def test_page_refresh_keeps_texts_and_only_a_newly_listed_document_is_requested(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        site.pages[7] = page(7, kinds=MOVED + [("006", "AANGENOMEN TEKST")])
        report = self.read_pages(site)
        self.assertEqual((report.counts["imported"], report.counts["curated"]), (1, 0))
        self.assertEqual((DocumentText.objects.count(), DocumentXml.objects.count()), (3, 3))
        self.assertEqual(self.texts(site).counts["stored"], 1)
        self.assertEqual(site.pdfs()[-1], "56K0007006")

    def test_bulk_page_import_opens_no_review_item_for_a_reference_it_cannot_open(self):
        left = ["Article 1er", "Voir le rapport (DOC 56 0007/003)."]
        right = ["Artikel 1", "Zie het verslag (DOC 56 0007/003) erover."]
        site = Site({7: page(7)}, bodies={"56K0007004": pdf([two_columns(left, right)])})
        self.read_pages(site)
        entries = []
        self.texts(site, log=entries.append)
        opened = [[n for n in e["message"].split("; ") if not n.startswith("no version of the text found")] for e in entries]
        self.assertEqual(opened, [[], ["2 reference(s) to other documents cannot be opened"], []])  # one in each language column
        self.read_pages(site)
        self.assertEqual(ReviewItem.objects.count(), 0)
        self.assertEqual({r["status"] for r in DocumentXml.objects.get(document__number="004").references}, {"not-imported"})
        self.assertContains(self.client.get("/d/56K7/doc/004/"), UNOPENED_WORDING)

    def test_limit_counts_dossiers_and_is_the_same_on_a_second_run(self):
        site = Site({n: page(n) for n in (1, 2, 3)})
        self.read_pages(site)
        report = self.texts(site, limit=2)
        self.assertEqual((report.dossiers, report.counts["stored"]), (2, 6))
        self.assertIn("limit of 2", report.stopped)
        report = self.texts(site, limit=2)
        self.assertEqual((report.dossiers, report.counts["fresh"], report.counts["stored"]), (2, 6, 0))
        report = self.texts(site, first=3)
        self.assertEqual((report.dossiers, report.counts["stored"], report.stopped), (1, 3, ""))

    def test_interrupt_and_lost_database_end_the_run_with_a_report(self):
        site = Site({7: page(7)}, interrupt={"56K0007004"})
        self.read_pages(site)
        report = self.texts(site)
        self.assertEqual(report.counts["stored"], 1)
        self.assertIn("interrupted by the user at 56K0007004", report.stopped)
        site.interrupt.clear()
        for lost in (OperationalError("server closed the connection"), InterfaceError("connection already closed")):
            with self.subTest(lost=lost), mock.patch("legislation.bulktexts.store_text", side_effect=lost):
                report = self.texts(site)
            self.assertIn("database could not be reached at 56K0007004", report.stopped)
            self.assertIn(type(lost).__name__, report.stopped)

    def test_trouble_between_two_dossiers_also_ends_with_a_report(self):
        site = Site({1: page(1), 2: page(2)})
        self.read_pages(site)
        real = bulktexts.curated_reason
        for trouble, words in ((OperationalError("server closed the connection"), "database could not be reached at 56K2"),
                               (KeyboardInterrupt(), "interrupted by the user at 56K2")):
            def at_dossier_2(code, dossier, trouble=trouble):
                if code == "56K2":
                    raise trouble
                return real(code, dossier)

            with self.subTest(words=words), mock.patch("legislation.bulktexts.curated_reason", at_dossier_2):
                report = self.texts(site)
            self.assertIn(words, report.stopped)
            self.assertEqual(DocumentText.objects.count(), 3)

    def test_missing_archive_file_is_a_reported_failure(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        DocumentText.objects.all().delete()
        snap = SourceSnapshot.objects.get(url__endswith="56K0007004.pdf")
        path = Path(self.archive_dir) / snap.sha256[:2] / snap.sha256
        path.chmod(0o600)
        path.unlink()
        report = self.texts(site)
        self.assertEqual((report.counts["failed"], report.counts["stored"]), (1, 2))
        self.assertIn("56K0007004", report.problems[0][2])

    def test_bad_arguments_are_refused(self):
        for args, kw in (((0,), {}), ((1000,), {}), ((56, 0), {}), ((56, 5, 2), {}), ((56, 1, 100000), {}),
                         ((56,), {"limit": -1}), ((56,), {"stop_after_failures": -1}), ((56,), {"stop_after_not_pdf": -1})):
            with self.subTest(args=args, kw=kw), self.assertRaises(ValueError):
                import_texts(*args, policy=policy(), **kw)


class BulkTextCommandTests(BulkTextBase):
    def run_command(self, site, *args):
        out, err = StringIO(), StringIO()
        self.shared = policy()
        self.from_settings = mock.Mock(return_value=self.shared)
        with mock.patch("sources.importer.fetch", site), mock.patch("legislation.bulktexts.FetchPolicy.from_settings", self.from_settings):
            try:
                call_command("import_texts", "56", *args, stdout=out, stderr=err)
            except CommandError as exc:
                return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""

    def test_command_reports_counts_and_writes_a_log(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        out, err, failure = self.run_command(site)
        self.assertEqual((err, failure), ("", ""))
        self.assertIn("dossiers gone through: 1", out)
        self.assertIn("stored: 3", out)
        self.assertEqual(self.from_settings.call_count, 1)
        self.assertTrue(all(p is self.shared for p in site.policies[-3:]), "the command's one policy reaches every request")
        log = next((Path(self.archive_dir) / "var" / "bulk").glob("56K-texts-*.jsonl"))
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(e["code"], e["outcome"]) for e in lines], [("56K0007001", "stored"), ("56K0007004", "stored"), ("56K0007005", "stored")])

    def test_command_fails_loudly_on_unreadable_documents_and_not_on_a_limit(self):
        site = Site({1: page(1), 2: page(2)}, bodies={"56K0002004": b"<html>nee</html>"})
        self.read_pages(site)
        out, err, failure = self.run_command(site, "--limit", "1")
        self.assertEqual((failure, err), ("", ""))
        self.assertIn("stopped: the limit of 1", out)
        out, err, failure = self.run_command(site)
        self.assertIn("56K0002004: not-pdf", err)
        self.assertIn("0 PDF(s) could not be read as text, 1 answer(s) were not PDF files and 0 request(s) failed", failure)

    def test_command_fails_loudly_on_a_failed_request_and_on_an_interrupted_run(self):
        site = Site({7: page(7)}, broken={"56K0007004"})
        self.read_pages(site)
        out, err, failure = self.run_command(site)
        self.assertIn("1 request(s) failed", failure)
        site.broken, site.interrupt = set(), {"56K0007004"}
        out, err, failure = self.run_command(site)
        self.assertIn("interrupted by the user at 56K0007004", failure)
        self.assertIn("dossiers gone through: 1", out)
        self.assertIn("stopped: interrupted", out)

    def test_command_refuses_bad_numbers(self):
        out, err, failure = self.run_command(Site({}), "--limit", "-1")
        self.assertIn("must not be negative", failure)
