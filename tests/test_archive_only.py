"""Rebuilds from the archive only (fix item PREP-0): with --archive-only the three PDF import steps make no request at
all. A document whose copy is in the archive is read from there; a document that would need a request is counted as
waiting and left as it is; without a limit the dry run's number of requests is the number of documents a run with the
switch leaves waiting (with a limit the sheet and report runs may leave more, never fewer). Nothing is fetched: every test replaces the fetcher with one that fails the test when it is called."""
from contextlib import contextmanager
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command

from legislation import discussion
from legislation.amendments import PARSER_VERSION
from legislation.bulkamendments import import_amendments
from legislation.bulkamendments import plan as plan_sheets
from legislation.bulkreports import import_reports
from legislation.bulkreports import plan as plan_reports
from legislation.bulktexts import import_texts, plan_adopted, plan_main
from legislation.models import Amendment, DiscussionReading, DocumentText, SheetReading
from sources.models import Document, SourceSnapshot

from .discussion_builder import report as discussion_report
from .pdf_builder import pdf
from .test_bulkamendments import KINDS as SHEET_KINDS
from .test_bulkamendments import BulkAmendmentBase
from .test_bulktexts import Site, page, policy
from .test_discussion import KINDS as REPORT_KINDS
from .test_discussion import DiscussionBase

NOT_A_PDF = b"<html>Onderhoud</html>"
NO_TEXT = pdf([[(50, 100, "x")]])  # a PDF without usable text, as a scan would be: kept in the archive, cannot be read


class NoFetch:
    """Stands in for the fetcher; any call is a request the switch should have prevented."""

    def __init__(self):
        self.calls = []

    def __call__(self, url, policy=None):
        self.calls.append(url)
        raise AssertionError(f"a request was made with --archive-only: {url}")


class ArchiveOnlyBase(BulkAmendmentBase):
    @contextmanager
    def offline(self):
        """Replace the fetcher where the import steps call it and where it is defined."""
        forbid = NoFetch()
        with mock.patch("sources.importer.fetch", forbid), mock.patch("sources.fetch.fetch", forbid):
            yield forbid

    def command(self, name, *args):
        out, err = StringIO(), StringIO()
        try:
            call_command(name, "56", *args, stdout=out, stderr=err)
        except CommandError as exc:
            return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""


class TextsTests(ArchiveOnlyBase):
    def test_documents_without_a_copy_wait_and_are_left_as_they_are(self):
        self.read_pages(Site({7: page(7), 8: page(8, kinds=[("002", "AMENDEMENT")])}))
        entries = []
        with self.offline() as forbid:
            planned = plan_adopted(56, 1, 99999, policy())
            report = import_texts(56, archive_only=True, policy=policy(), log=entries.append)
        self.assertEqual((planned.to_request, planned.archived, planned.dossiers), (3, 0, 1))
        self.assertEqual(forbid.calls, [])
        self.assertEqual((report.waiting, report.counts["stored"], report.stopped, report.limit_reached), (planned.to_request, 0, "", False))
        self.assertEqual((DocumentText.objects.count(), SourceSnapshot.objects.filter(kind="pdf").count(), entries), (0, 0, []))

    def test_a_new_extractor_reads_every_archived_copy_again_without_a_request(self):
        site = Site({7: page(7)})
        self.read_pages(site)
        self.texts(site)
        DocumentText.objects.update(extractor_version="older")
        with self.offline() as forbid:
            planned = plan_adopted(56, 1, 99999, policy())
            report = import_texts(56, archive_only=True, policy=policy())
        self.assertEqual((planned.archived, planned.to_request), (3, 0))
        self.assertEqual((forbid.calls, report.counts["stored"], report.waiting), ([], 3, 0))
        self.assertFalse(DocumentText.objects.filter(extractor_version="older").exists())

    def test_an_answer_kept_that_is_not_a_pdf_waits_and_is_counted_as_a_request(self):
        site = Site({7: page(7)}, bodies={"56K0007004": NOT_A_PDF})
        self.read_pages(site)
        self.assertEqual(self.texts(site).counts["not-pdf"], 1)
        DocumentText.objects.update(extractor_version="older")
        with self.offline() as forbid:
            planned = plan_adopted(56, 1, 99999, policy())
            report = import_texts(56, archive_only=True, policy=policy())
        self.assertEqual((planned.archived, planned.to_request), (2, 1))
        self.assertEqual((forbid.calls, report.counts["stored"], report.counts["not-pdf"], report.waiting), ([], 2, 0, 1))

    def test_scope_main_waits_without_a_request_and_the_limit_is_not_what_stopped_it(self):
        self.read_pages(Site({7: page(7), 8: page(8, kinds=[("002", "AMENDEMENT")])}))
        with self.offline() as forbid:
            self.assertEqual(plan_main(56, 1, 99999, policy()).to_request, 2)
            for limit in (0, 1):
                with self.subTest(limit=limit):
                    report = import_texts(56, scope="main", limit=limit, archive_only=True, policy=policy())
                    self.assertEqual((report.waiting, report.stopped, report.limit_reached), (2, "", False))
        self.assertEqual(forbid.calls, [])
        self.assertFalse(DocumentText.objects.exists())

    def test_asking_again_for_unreadable_copies_is_refused(self):
        with self.assertRaises(ValueError):
            import_texts(56, archive_only=True, refetch_unreadable=True, policy=policy())
        out, err, failure = self.command("import_texts", "--archive-only", "--refetch-unreadable")
        self.assertIn("makes no request", failure)

    def test_command_dry_run_counts_what_the_run_leaves_waiting(self):
        site = Site({7: page(7), 9: page(9)})
        self.read_pages(site)
        self.texts(site, last=8)  # dossier 7 only: its three texts are stored and their copies archived
        DocumentText.objects.update(extractor_version="older")
        with self.offline() as forbid, mock.patch("legislation.bulktexts.FetchPolicy.from_settings", return_value=policy()):
            out, err, failure = self.command("import_texts", "--archive-only", "--dry-run")
            self.assertEqual(failure, "")
            self.assertIn("documents to obtain: 6 in 2 dossier(s)", out)
            self.assertIn("to be requested from the site: 3", out)
            self.assertIn("with a copy in the archive, read without a request: 3", out)
            self.assertIn("--archive-only: none is requested, they are counted as waiting", out)
            self.assertIn("dry run: nothing was requested and nothing was written", out)
            self.assertEqual(DocumentText.objects.filter(extractor_version="older").count(), 3, "the dry run writes nothing")
            out, err, failure = self.command("import_texts", "--archive-only")
        self.assertEqual((forbid.calls, failure), ([], ""))
        self.assertIn("stored: 3", out)
        self.assertIn("waiting for a run that may ask the site: 3", out)

    def test_command_dry_run_of_scope_main(self):
        self.read_pages(Site({7: page(7), 8: page(8, kinds=[("002", "AMENDEMENT")])}))
        with self.offline() as forbid, mock.patch("legislation.bulktexts.FetchPolicy.from_settings", return_value=policy()):
            out, err, failure = self.command("import_texts", "--scope", "main", "--archive-only", "--dry-run")
            self.assertEqual(failure, "")
            self.assertIn("to be requested from the site: 2", out)
            self.assertIn("dry run: nothing was requested and nothing was written", out)
            out, err, failure = self.command("import_texts", "--scope", "main", "--archive-only")
        self.assertEqual((forbid.calls, failure), ([], ""))
        self.assertIn("waiting for a run that may ask the site: 2", out)
        self.assertNotIn("the limit of", out)


class SheetsTests(ArchiveOnlyBase):
    def test_sheets_without_a_copy_wait_and_nothing_is_read(self):
        self.read_pages(self.site())
        with self.offline() as forbid:
            planned = plan_sheets(56, policy=policy(), archive_only=True)
            report = import_amendments(56, archive_only=True, policy=policy())
        self.assertEqual((planned["request"], planned["archive"]), (2, 0))
        self.assertEqual((forbid.calls, report.waiting, report.documents, report.counts["stored"], report.stopped), ([], 2, 0, 0, ""))
        self.assertEqual((SheetReading.objects.count(), Amendment.objects.count()), (0, 0))

    def test_a_new_reader_and_a_new_extractor_read_from_the_archive_only(self):
        site = self.site()
        self.read_pages(site)
        self.sheets(site)
        with self.offline() as forbid:
            with mock.patch("legislation.bulkamendments.PARSER_VERSION", "amendments-9.9"):
                reread = import_amendments(56, archive_only=True, policy=policy())
            DocumentText.objects.update(extractor_version="older")
            stored = import_amendments(56, archive_only=True, policy=policy())
        self.assertEqual(forbid.calls, [])
        self.assertEqual((reread.counts["reread"], reread.waiting, stored.counts["stored"], stored.waiting), (2, 0, 2, 0))
        self.assertEqual(set(SheetReading.objects.values_list("reader_version", flat=True)), {PARSER_VERSION})

    def test_a_kept_answer_that_is_not_a_pdf_is_a_request_in_the_plan_and_waits_in_the_run(self):
        site = self.site(**{"56K0007005": NOT_A_PDF})
        self.read_pages(site)
        self.assertEqual(self.sheets(site).counts["not-pdf"], 1)
        with self.offline() as forbid:
            planned = plan_sheets(56, policy=policy())
            report = import_amendments(56, archive_only=True, policy=policy())
        self.assertEqual((planned["fresh"], planned["archive"], planned["request"]), (1, 0, 1), "the run would ask for it again")
        self.assertEqual((forbid.calls, report.waiting, report.counts["not-pdf"]), ([], planned["request"], 0))

    def test_command_with_the_switch(self):
        self.read_pages(self.site())
        with self.offline() as forbid:
            out, err, failure = self.command("import_amendments", "--archive-only", "--dry-run")
            self.assertEqual(failure, "")
            self.assertIn("to ask of the site: 2", out)
            self.assertIn("--archive-only: none is requested, they are counted as waiting", out)
            out, err, failure = self.command("import_amendments", "--archive-only")
            self.assertEqual((failure, err), ("", ""))
            self.assertIn("waiting for a run that may ask the site: 2", out)
            out, err, failure = self.command("import_amendments", "--archive-only", "--refetch-unreadable")
            self.assertIn("makes no request", failure)
        self.assertEqual(forbid.calls, [])

    def test_with_a_limit_an_archived_copy_that_cannot_be_read_lets_the_run_leave_more_waiting_than_the_plan(self):
        """The plan counts an archived copy against the limit before it is read; the run does not count one that
        cannot be read, so it goes on and may leave more sheets waiting than the plan's requests, never fewer."""
        site = self.site(**{"56K0007002": NO_TEXT})
        self.read_pages(site)
        first = self.sheets(site, limit=1)  # 002 is asked for and kept, unreadable; 005 is never asked for: no copy
        self.assertEqual((first.counts["unreadable"], first.limit_reached, site.pdfs()), (1, True, ["56K0007002"]))
        self.assertEqual(SHEET_KINDS[-1], ("005", "AMENDEMENT"))
        with self.offline() as forbid:
            planned = plan_sheets(56, limit=1, policy=policy(), archive_only=True)
            limited = import_amendments(56, limit=1, archive_only=True, policy=policy())
            unlimited_plan = plan_sheets(56, policy=policy(), archive_only=True)
            unlimited = import_amendments(56, archive_only=True, policy=policy())
        self.assertEqual(forbid.calls, [])
        self.assertEqual((planned["archive"], planned["request"], planned["beyond-limit"]), (1, 0, 1))
        self.assertEqual((limited.counts["unreadable"], limited.documents, limited.waiting, limited.limit_reached), (1, 0, 1, False))
        self.assertEqual((unlimited_plan["request"], unlimited.waiting), (1, 1), "without a limit the two agree")
        self.assertEqual(SheetReading.objects.count(), 0, "no reading is stored")


class ReportsTests(DiscussionBase, ArchiveOnlyBase):
    def test_reports_without_a_copy_wait_and_a_new_reader_reads_the_archive(self):
        site = self.load(reports=False, read=False)
        with self.offline() as forbid:
            planned = plan_reports(56, policy=policy(), archive_only=True)
            report = import_reports(56, archive_only=True, policy=policy())
            out, err, failure = self.command("import_reports", "--archive-only")
        self.assertEqual(planned["request"], 1)
        self.assertEqual((forbid.calls, report.waiting, report.documents, DiscussionReading.objects.filter(kind="report").count()), ([], 1, 0, 0))
        self.assertEqual(failure, "")
        self.assertIn("waiting for a run that may ask the site: 1", out)
        self.reports(site)
        with self.offline() as forbid:
            with mock.patch.object(discussion, "REPORT_VERSION", "reports-9.9 passages-0.1"):
                reread = import_reports(56, archive_only=True, policy=policy())
            DocumentText.objects.filter(document__code_raw="56K0007003").update(extractor_version="older")
            out, err, failure = self.command("import_reports", "--archive-only", "--dry-run")
            stored = import_reports(56, archive_only=True, policy=policy())
        self.assertEqual(forbid.calls, [])
        self.assertEqual((reread.counts["reread"], reread.waiting, stored.counts["stored"], stored.waiting), (1, 0, 1, 0))
        self.assertIn("to read from a copy in the archive, no request: 1", out)

    def test_asking_again_for_unreadable_copies_is_refused(self):
        with self.assertRaises(ValueError):
            import_reports(56, archive_only=True, refetch_unreadable=True, policy=policy())
        out, err, failure = self.command("import_reports", "--archive-only", "--refetch-unreadable")
        self.assertIn("makes no request", failure)

    def test_with_a_limit_an_archived_copy_that_cannot_be_read_lets_the_run_leave_more_waiting_than_the_plan(self):
        site = self.site(kinds=REPORT_KINDS + [("005", "VERSLAG")], rapport=NO_TEXT, **{"56K0007005": discussion_report()})
        self.load(site, reports=False, read=False)
        first = self.reports(site, limit=1)  # 003 is asked for and kept, unreadable; 005 is never asked for: no copy
        self.assertEqual((first.counts["unreadable"], first.limit_reached), (1, True))
        self.assertNotIn("56K0007005", site.pdfs())
        with self.offline() as forbid:
            planned = plan_reports(56, limit=1, policy=policy(), archive_only=True)
            limited = import_reports(56, limit=1, archive_only=True, policy=policy())
            unlimited_plan = plan_reports(56, policy=policy(), archive_only=True)
            unlimited = import_reports(56, archive_only=True, policy=policy())
        self.assertEqual(forbid.calls, [])
        self.assertEqual((planned["archive"], planned["request"], planned["beyond-limit"]), (1, 0, 1))
        self.assertEqual((limited.counts["unreadable"], limited.documents, limited.waiting, limited.limit_reached), (1, 0, 1, False))
        self.assertEqual((unlimited_plan["request"], unlimited.waiting), (1, 1), "without a limit the two agree")
