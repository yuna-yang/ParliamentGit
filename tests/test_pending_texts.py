"""The text step with the scope "main": the main document of every dossier, pending bills included."""
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command

from legislation.bulktexts import READ_SECONDS, import_texts, main_rank
from legislation.models import DocumentText, TextStage
from sources.models import Document

from .pdf_builder import pdf
from .test_bulktexts import BulkTextBase, Site, page, policy

PENDING = []  # a dossier that lists only its main document


def set_types(**labels):
    """The type printed for the main document of a dossier, e.g. k3="WETSVOORSTEL - KAMER" (the test page prints one label for all)."""
    for key, label in labels.items():
        Document.objects.filter(dossier__number=key[1:], is_main=True).update(type_label=label)


class MainScopeTests(BulkTextBase):
    def main(self, site, **kw):
        return self.texts(site, scope="main", **kw)

    def test_main_document_of_a_pending_dossier_is_stored_and_no_other_document_is_requested(self):
        site = Site({7: page(7), 8: page(8, kinds=[("002", "AMENDEMENT")]), 9: page(9, kinds=PENDING)})
        self.read_pages(site)
        entries = []
        mine = policy()
        report = self.main(site, log=entries.append, policy=mine)
        self.assertEqual(sorted(site.pdfs()), ["56K0007001", "56K0008001", "56K0009001"])  # no adopted text, sheet or report
        self.assertEqual((report.counts["stored"], report.dossiers, report.stopped), (3, 3, ""))
        self.assertTrue(all(p is mine for p in site.policies[-3:]), "one fetch policy for the run, so the pause holds")
        self.assertTrue(all(e["requested"] and e["outcome"] == "stored" for e in entries))
        self.assertContains(self.client.get("/d/56K9/doc/001/"), "Deze wet regelt")
        self.assertFalse(TextStage.objects.filter(dossier__number="9").exists(), "a pending dossier gets no version of its text")

    def test_default_scope_still_leaves_pending_dossiers_alone(self):
        site = Site({7: page(7), 9: page(9, kinds=PENDING)})
        self.read_pages(site)
        self.texts(site)
        self.assertEqual(site.pdfs(), ["56K0007001", "56K0007004", "56K0007005"])

    def test_bills_come_before_other_proposals_and_those_before_the_rest_newest_first(self):
        site = Site({n: page(n, kinds=PENDING) for n in range(1, 8)})
        self.read_pages(site)
        set_types(k1="WETSVOORSTEL - KAMER", k2="VERSLAG - KAMER", k3="VOORSTEL VAN RESOLUTIE - KAMER", k4="WETSONTWERP - KAMER",
                  k5="TABELLEN OF LIJSTEN - KAMER", k6="VOORSTEL TOT HERZIENING - KAMER", k7="VOORDRACHT VAN KANDIDATEN - KAMER")
        self.main(site)
        self.assertEqual([int(name[3:7]) for name in site.pdfs()], [4, 1, 6, 3, 7, 5, 2])

    def test_rank_reads_the_printed_label_only(self):
        ranks = {label: main_rank(label) for label in ("WETSONTWERP - KAMER", "wetsvoorstel - kamer", "OVERGEZONDEN ONTWERP",
                                                         "VOORSTEL REGLEMENT - KAMER", "VOORDRACHT VAN KANDIDATEN - KAMER", "VERSLAG - KAMER", "")}
        self.assertEqual(list(ranks.values()), [0, 0, 0, 1, 2, 2, 2])

    def test_second_run_requests_nothing_and_counts_the_texts_as_fresh_without_log_lines(self):
        site = Site({7: page(7), 9: page(9, kinds=PENDING)})
        self.read_pages(site)
        self.main(site)
        before = list(site.requested)
        entries = []
        report = self.main(site, log=entries.append)
        self.assertEqual((site.requested, report.counts["fresh"], report.counts["stored"], report.dossiers, entries), (before, 2, 0, 0, []))

    def test_main_document_stored_by_the_default_scope_is_not_requested_again(self):
        site = Site({7: page(7), 9: page(9, kinds=PENDING)})
        self.read_pages(site)
        self.texts(site)
        del site.requested[:]
        report = self.main(site)
        self.assertEqual((site.pdfs(), report.counts["fresh"], report.counts["stored"]), (["56K0009001"], 1, 1))

    def test_text_of_another_extractor_version_is_rebuilt_from_the_archive(self):
        site = Site({9: page(9, kinds=PENDING)})
        self.read_pages(site)
        self.main(site)
        DocumentText.objects.update(extractor_version="older")
        del site.requested[:]
        report = self.main(site)
        self.assertEqual((site.requested, report.counts["stored"]), ([], 1))
        self.assertFalse(DocumentText.objects.filter(extractor_version="older").exists())

    def test_limit_is_a_number_of_requests_and_a_second_run_goes_on(self):
        site = Site({n: page(n, kinds=PENDING) for n in range(1, 6)})
        self.read_pages(site)
        report = self.main(site, limit=2)
        self.assertEqual((site.pdfs(), report.counts["stored"], report.waiting, report.limit_reached), (["56K0005001", "56K0004001"], 2, 3, True))
        self.assertIn("limit of 2 requests", report.stopped)
        self.assertIn("3 document(s) still need a request", report.stopped)
        del site.requested[:]
        report = self.main(site, limit=2)
        self.assertEqual((site.pdfs(), report.counts["fresh"], report.waiting), (["56K0003001", "56K0002001"], 2, 1))
        report = self.main(site, limit=2)
        self.assertEqual((report.counts["stored"], report.waiting, report.stopped, report.limit_reached), (1, 0, "", False))

    def test_documents_that_need_no_request_do_not_use_the_limit(self):
        blank = pdf([[(50, 100, "x")]])  # a scan: archived by the first run, unreadable on every run
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)}, bodies={"56K0003001": blank})
        self.read_pages(site)
        Document.objects.filter(code_raw="56K0002001").update(size_kb=99999)  # listed over the limit: never requested
        report = self.main(site, limit=1, policy=policy(max_bytes=1000 * 1024))
        self.assertEqual((site.pdfs(), report.counts["unreadable"], report.counts["too-large"], report.waiting), (["56K0003001"], 1, 1, 1))
        del site.requested[:]
        report = self.main(site, limit=1, policy=policy(max_bytes=1000 * 1024))
        self.assertEqual((site.pdfs(), report.counts["stored"], report.counts["unreadable"], report.counts["too-large"], report.waiting),
                         (["56K0001001"], 1, 1, 1, 0), "the scan and the oversized document are gone through again without a request")

    def test_dossier_from_a_case_file_is_left_alone(self):
        site = Site({8: page(8, kinds=PENDING), 9: page(9, kinds=PENDING)})
        self.read_pages(site)
        with mock.patch("sources.bulk.has_case_file", lambda code: code == "56K8"):
            report = self.main(site)
        self.assertEqual((site.pdfs(), report.curated, report.dossiers), (["56K0009001"], 1, 1))

    def test_senate_main_document_and_number_range(self):
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)})
        self.read_pages(site)
        Document.objects.filter(code_raw="56K0002001").update(body="S")
        report = self.main(site, first=2)
        self.assertEqual((site.pdfs(), report.dossiers), (["56K0003001"], 1))

    def test_failures_in_a_row_stop_the_run(self):
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)}, broken={"56K0003001", "56K0002001"})
        self.read_pages(site)
        report = self.main(site, stop_after_failures=2)
        self.assertEqual((site.pdfs(), report.counts["failed"], report.limit_reached), (["56K0003001", "56K0002001"], 2, False))
        self.assertIn("2 requests in a row failed", report.stopped)
        self.assertEqual(report.dossiers, 2, "the documents gone through before the stop are counted")

    def test_documents_gone_through_are_counted_when_the_run_is_interrupted(self):
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)}, interrupt={"56K0001001"})
        self.read_pages(site)
        report = self.main(site)
        self.assertEqual((report.counts["stored"], report.dossiers), (2, 2))
        self.assertIn("interrupted by the user at 56K0001001", report.stopped)

    def test_answer_that_was_not_a_pdf_is_announced_as_a_request_on_the_next_run(self):
        notice = b"<html><body>Onderhoud</body></html>"  # kept in the archive as the answer for the address, and asked for again
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)}, bodies={"56K0003001": notice, "56K0002001": notice})
        self.read_pages(site)
        report = self.main(site)
        self.assertEqual((report.counts["not-pdf"], report.counts["stored"]), (2, 1))
        del site.requested[:]
        seen = []
        report = self.main(site, limit=1, announce=lambda plan, policy: seen.append(plan))
        (plan,) = seen
        self.assertEqual((plan.to_request, plan.archived, plan.requests(1), plan.requests(0)), (2, 0, 1, 2))
        self.assertEqual((site.pdfs(), report.waiting), (["56K0003001"], 1), "what was announced is what is done")

    def test_plan_is_announced_before_the_first_request(self):
        site = Site({n: page(n, kinds=PENDING) for n in range(1, 7)})
        self.read_pages(site)
        self.main(site, first=6)  # dossier 6 is stored
        DocumentText.objects.all().delete()  # ... and now only its PDF is in the archive
        self.main(site, first=5, last=5)  # dossier 5 is current
        Document.objects.filter(code_raw="56K0004001").update(size_kb=99999)
        Document.objects.filter(code_raw="56K0003001").update(pdf_url="")
        del site.requested[:]
        seen = []

        def announce(plan, policy):
            seen.append((plan, list(site.requested), policy))

        mine = policy(max_bytes=1000 * 1024)
        mine.min_interval = 5.0
        mine.sleep = lambda seconds: None
        with mock.patch("sources.bulk.has_case_file", lambda code: code == "56K2"):
            self.main(site, announce=announce, policy=mine, limit=0)
        (plan, requested_before, announced_policy), = seen
        self.assertIs(announced_policy, mine)
        self.assertEqual(requested_before, [], "announced before any request")
        self.assertEqual((len(plan.documents), plan.to_request, plan.archived, plan.too_large, plan.no_file, plan.fresh, plan.curated),
                         (4, 1, 1, 1, 1, 1, 1))
        self.assertEqual((plan.requests(0), plan.requests(5), plan.seconds(mine, 0)), (1, 1, 5.0 + READ_SECONDS))
        self.assertEqual(site.pdfs(), ["56K0001001"])

    def test_unknown_scope_is_refused(self):
        with self.assertRaises(ValueError):
            import_texts(56, scope="everything", policy=policy())


class MainScopeCommandTests(BulkTextBase):
    def run_command(self, site, *args):
        out, err = StringIO(), StringIO()
        shared = policy()
        with mock.patch("sources.importer.fetch", site), mock.patch("legislation.bulktexts.FetchPolicy.from_settings", return_value=shared):
            try:
                call_command("import_texts", "56", *args, stdout=out, stderr=err)
            except CommandError as exc:
                return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""

    def test_command_announces_the_run_and_a_reached_limit_is_no_error(self):
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2, 3)})
        self.read_pages(site)
        out, err, failure = self.run_command(site, "--scope", "main", "--limit", "2")
        self.assertEqual((err, failure), ("", ""))
        self.assertIn("main documents to obtain: 3", out)
        self.assertIn("to be requested from the site: 3 (this run: at most 2", out)
        self.assertIn("estimated duration of the requests", out)
        self.assertLess(out.index("main documents to obtain"), out.index("documents: stored: 2"))
        self.assertIn("stopped: the limit of 2 requests was reached; 1 document(s) still need a request", out)
        out, err, failure = self.run_command(site, "--scope", "main")
        self.assertIn("stored: 1", out)
        self.assertIn("fresh: 2", out)
        self.assertEqual(failure, "")

    def test_command_counts_archived_copies_that_a_refetch_asks_for_again(self):
        site = Site({n: page(n, kinds=PENDING) for n in (1, 2)}, bodies={"56K0002001": pdf([[(50, 100, "x")]])})  # a scan: archived, unreadable
        self.read_pages(site)
        self.run_command(site, "--scope", "main")
        del site.requested[:]
        out, err, failure = self.run_command(site, "--scope", "main")
        self.assertIn("to be requested from the site: 0 (this run: at most 0)", out)
        self.assertIn("read without a request: 1\n", out)
        self.assertEqual(site.pdfs(), [])
        out, err, failure = self.run_command(site, "--scope", "main", "--refetch-unreadable")
        self.assertIn("to be requested from the site: 0 (this run: at most 1)", out)
        self.assertIn("read without a request: 1 (with --refetch-unreadable each of them that cannot be read is requested again: up to 1 more request, counted", out)
        self.assertIn("estimated duration of the requests: 0 minutes (1 x (", out)
        self.assertEqual(site.pdfs(), ["56K0002001"], "what was announced is what is done")

    def test_command_fails_loudly_when_a_main_document_cannot_be_read(self):
        site = Site({1: page(1, kinds=PENDING)}, bodies={"56K0001001": pdf([[(50, 100, "x")]])})
        self.read_pages(site)
        out, err, failure = self.run_command(site, "--scope", "main")
        self.assertIn("56K0001001: unreadable", err)
        self.assertIn("1 PDF(s) could not be read as text", failure)

    def test_command_refuses_an_unknown_scope(self):
        with self.assertRaises(CommandError):
            call_command("import_texts", "56", "--scope", "everything", stdout=StringIO(), stderr=StringIO())
