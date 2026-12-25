import json
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command

from legislation import bulkamendments
from legislation.bulkamendments import import_amendments, plan, sheet_documents
from legislation.models import Amendment, DocumentText, SheetReading, TextStage
from sources.models import Dossier, ImportRun, ReviewItem, SourceSnapshot

from .fiche_builder import author_row_a, fiche, sub_doc
from .pdf_builder import pdf, two_columns
from .test_bulktexts import BulkTextBase, Site, page, policy

KINDS = [("002", "AMENDEMENT"), ("003", "VERSLAG"), ("004", "AANGENOMEN TEKST"), ("005", "AMENDEMENT")]


def sheet_pdf(first=1, count=1, target="Art. 3", signed="Cor Tester (Open Vld)", proposed="De nieuwe tekst is die van de wet.") -> bytes:
    """A sheet as legislature 56 prints it: Dutch left, French right, one amendment to a page."""
    pages = []
    for number in range(first, first + count):
        nl = [f"Nr. {number} van de heer Tester", target, "Het eerste lid vervangen als volgt:", f"“{proposed}”",
              "VERANTWOORDING", "Omdat het beter is voor de mensen en voor de wet."]
        fr = [f"N° {number} de M. Tester", target, "Remplacer le premier alinéa par ce qui suit:", "“Le texte nouveau est celui de la loi.”",
              "JUSTIFICATION", "Parce que c'est mieux pour les gens et pour la loi."]
        pages.append(two_columns(nl, fr, gap_after=(0, 1, 2, 3, 4)) + [(100, 420, signed)])
    return pdf(pages)


def with_author(number: int) -> bytes:
    dossier = f"{number:04d}"
    return fiche(code=f"56K{dossier}", dossier=dossier, leg="56", title=f"Wetsvoorstel nummer {number}", subdocs=[
        sub_doc("002", "AMENDEMENT", "04/04/2025", "05/04/2025", [author_row_a("Cor, Tester", "Open Vld", key="00972")], dossier=dossier, leg="56")])


class BulkAmendmentBase(BulkTextBase):
    def sheets(self, site, **kw):
        with mock.patch("sources.importer.fetch", site):
            return import_amendments(56, **({"policy": policy()} | kw))

    def site(self, pages=None, **bodies):
        pages = pages or {7: page(7, kinds=KINDS), 8: page(8, kinds=[("002", "VERSLAG")])}
        return Site(pages, bodies={"56K0007002": sheet_pdf(1, 2), "56K0007005": sheet_pdf(3)} | bodies)


class BulkAmendmentTests(BulkAmendmentBase):
    def test_sheets_are_fetched_read_and_stored_as_read_by_software(self):
        site = self.site()
        self.read_pages(site)
        runs, entries = ImportRun.objects.count(), []
        with mock.patch("legislation.bulktexts.rebuild_detected") as finder:
            report = self.sheets(site, log=entries.append)
        self.assertEqual(site.pdfs(), ["56K0007002", "56K0007005"])  # the sheets only: no report, no adopted text, no main document
        self.assertEqual((report.counts["stored"], report.documents, report.states, report.amendments_read, report.amendments_not_read, report.problems),
                         (2, 2, {"full": 2, "part": 0, "refused": 0}, 3, 0, []))
        finder.assert_not_called()  # a sheet is no version of the text: the versions and their counts are left as they are
        self.assertEqual(list(Amendment.objects.values_list("document__code_raw", "number", "origin", "parser_version", "not_read")),
                         [("56K0007002", 1, "software", "amendments-0.2", ""), ("56K0007002", 2, "software", "amendments-0.2", ""),
                          ("56K0007005", 3, "software", "amendments-0.2", "")])
        reading = SheetReading.objects.get(document__code_raw="56K0007002")
        self.assertEqual((reading.origin, reading.reader_version, reading.refused, reading.notes), ("software", "amendments-0.2", "", []))
        am = Amendment.objects.get(number=1)
        self.assertEqual(am.signatures, [{"text": "Cor Tester (Open Vld)", "anchor": "p1-13"}])
        self.assertEqual(am.parts.get(language="nl", role="proposed").text, "“De nieuwe tekst is die van de wet.”")
        self.assertEqual((ReviewItem.objects.count(), ImportRun.objects.count()), (0, runs))  # nobody is assigned; no import run
        text = DocumentText.objects.get(document__code_raw="56K0007002")
        self.assertEqual(text.snapshot.url, "https://www.dekamer.be/FLWB/PDF/56/0007/56K0007002.pdf")  # the stored copy is the evidence
        self.assertEqual([(e["code"], e["outcome"], e["requested"], e["sheet"]["state"], e["sheet"]["read"]) for e in entries],
                         [("56K0007002", "stored", True, "full", 2), ("56K0007005", "stored", True, "full", 1)])
        self.assertEqual(TextStage.objects.count(), 0)

    def test_second_run_requests_nothing_and_a_new_reader_reads_the_stored_text_again(self):
        site = self.site()
        self.read_pages(site)
        self.sheets(site)
        del site.requested[:]
        report = self.sheets(site)
        self.assertEqual((site.requested, report.counts["fresh"], report.documents), ([], 2, 0))
        with mock.patch.object(bulkamendments, "PARSER_VERSION", "amendments-9.9"), mock.patch("legislation.handlers.AMENDMENT_PARSER", "amendments-9.9"):
            report = self.sheets(site)
            self.assertEqual((site.requested, report.counts["reread"], report.states["full"], report.amendments_read), ([], 2, 2, 3))
            self.assertEqual(set(Amendment.objects.values_list("parser_version", flat=True)), {"amendments-9.9"})
            self.assertEqual(self.sheets(site).counts["fresh"], 2)

    def test_sheet_already_in_the_archive_is_not_requested_again(self):
        site = self.site()
        self.read_pages(site)
        self.sheets(site)
        DocumentText.objects.all().delete()  # as after a restore of the database from before the texts
        Amendment.objects.all().delete()
        SheetReading.objects.all().delete()
        del site.requested[:]
        found = plan(56, policy=policy())
        self.assertEqual((found["archive"], found["request"], found["seconds"]), (2, 0, 0))
        report = self.sheets(site)
        self.assertEqual((site.requested, report.counts["stored"], Amendment.objects.count()), ([], 2, 3))

    def test_what_cannot_be_read_is_stored_as_not_read_with_the_reason(self):
        site = self.site(**{"56K0007002": sheet_pdf(1, 2, target="Wat de bepaling betreft"),
                            "56K0007005": pdf([[(50, 120, "Une page qui est dans la langue mais sans amendement du tout.")]])})
        self.read_pages(site)
        entries = []
        report = self.sheets(site, log=entries.append)
        self.assertEqual((report.states, report.amendments_read, report.amendments_not_read), ({"full": 0, "part": 0, "refused": 2}, 0, 2))
        am = Amendment.objects.get(number=1)
        self.assertIn("no target line (article) found after the heading; the sheet prints 'Wat de bepaling betreft'", am.not_read)
        self.assertEqual((set(am.parts.values_list("role", flat=True)), am.signatures), ({"heading"}, []))  # nothing of its text, no signature line
        self.assertIn("no amendment heading", SheetReading.objects.get(document__code_raw="56K0007005").refused)
        self.assertEqual(entries[1]["sheet"]["reasons"][0]["amendment"], None)
        self.assertEqual(ReviewItem.objects.count(), 0)
        self.assertEqual(self.sheets(site).counts["fresh"], 2)  # read by the running reader: not asked for or read again

    def test_limit_counts_the_sheets_that_are_not_up_to_date(self):
        site = self.site({7: page(7, kinds=KINDS), 9: page(9, kinds=[("002", "AMENDEMENT")])}, **{"56K0009002": sheet_pdf(1)})
        self.read_pages(site)
        report = self.sheets(site, limit=1)
        self.assertEqual((site.pdfs(), report.limit_reached, report.documents), (["56K0007002"], True, 1))
        report = self.sheets(site, limit=1)
        self.assertEqual((site.pdfs(), report.counts["fresh"], report.documents), (["56K0007002", "56K0007005"], 1, 1))
        report = self.sheets(site, limit=5)
        self.assertEqual((site.pdfs()[-1], report.limit_reached, report.stopped), ("56K0009002", False, ""))

    def test_plan_counts_without_a_request_or_a_write(self):
        site = self.site({7: page(7, kinds=KINDS), 9: page(9, kinds=[("002", "AMENDEMENT")], size=99999), 10: page(10, kinds=[("002", "AMENDEMENT")], pdf=False)})
        self.read_pages(site)
        del site.requested[:]
        found = plan(56, policy=policy(max_bytes=8 * 1024 * 1024))
        self.assertEqual({k: found[k] for k in ("sheets", "request", "too-large", "no-file", "fresh", "reread")},
                         {"sheets": 4, "request": 2, "too-large": 1, "no-file": 1, "fresh": 0, "reread": 0})
        self.assertEqual(found["seconds"], 4)  # two requests at no pause in tests, two seconds of reading each
        self.assertEqual(plan(56, limit=1, policy=policy())["beyond-limit"], 3)
        self.assertEqual((site.requested, DocumentText.objects.count(), SourceSnapshot.objects.filter(kind="pdf").count()), ([], 0, 0))

    def test_dossier_with_a_case_file_is_left_alone(self):
        site = self.site()
        self.read_pages(site)
        with mock.patch("sources.bulk.has_case_file", lambda code: code == "56K7"):
            report = self.sheets(site)
            self.assertEqual((site.pdfs(), report.curated, report.documents, plan(56, policy=policy())["curated"]), ([], 1, 0, 1))

    def test_failed_request_and_answer_that_is_not_a_pdf_are_problems_and_the_run_goes_on(self):
        site = self.site(**{"56K0007002": b"<html>onderhoud</html>"})
        site.broken.add("56K0007005")
        self.read_pages(site)
        report = self.sheets(site)
        self.assertEqual((report.counts["not-pdf"], report.counts["failed"], [p[:2] for p in report.problems]),
                         (1, 1, [("56K0007002", "not-pdf"), ("56K0007005", "failed")]))
        self.assertEqual((Amendment.objects.count(), SheetReading.objects.count()), (0, 0))

    def test_repeated_failures_stop_the_run(self):
        pages = {n: page(n, kinds=[("002", "AMENDEMENT")]) for n in range(1, 6)}
        site = Site(pages, broken={f"56K000{n}002" for n in range(1, 6)})
        self.read_pages(site)
        report = self.sheets(site, stop_after_failures=3)
        self.assertEqual((len(site.pdfs()), report.limit_reached), (3, False))
        self.assertIn("3 requests in a row failed", report.stopped)

    def test_page_import_reads_stored_sheets_again_as_software_and_links_a_sponsor_listed_for_the_sheet(self):
        site = Site({7: with_author(7)}, bodies={"56K0007002": sheet_pdf(1)})
        self.read_pages(site)
        self.sheets(site)
        self.assertEqual(Amendment.objects.get().sponsors.get().listed_author.name_raw, "Cor, Tester")
        self.read_pages(site, refresh_days=0)  # the page is read again: the documents are written again
        am = Amendment.objects.get()
        self.assertEqual((am.origin, am.not_read, ReviewItem.objects.count()), ("software", "", 0))
        self.assertEqual(SheetReading.objects.get().origin, "software")
        self.assertEqual(self.sheets(site).counts["fresh"], 1)

    def test_sheet_documents_follow_the_printed_label_and_bad_arguments_are_refused(self):
        site = self.site()
        self.read_pages(site)
        self.assertEqual([d.number for d in sheet_documents(Dossier.objects.prefetch_related("documents").get(number="7"))], ["002", "005"])
        for bad in (dict(legislature=0), dict(first=5, last=2), dict(limit=-1), dict(stop_after_failures=-1)):
            with self.assertRaises(ValueError):
                import_amendments(**({"legislature": 56} | bad))


class BulkAmendmentCommandTests(BulkAmendmentBase):
    def run_command(self, site, *args):
        out, err = StringIO(), StringIO()
        with mock.patch("sources.importer.fetch", site), mock.patch("legislation.bulkamendments.FetchPolicy.from_settings", lambda: policy()):
            try:
                call_command("import_amendments", "56", *args, stdout=out, stderr=err)
            except CommandError as exc:
                return out.getvalue(), err.getvalue(), str(exc)
        return out.getvalue(), err.getvalue(), ""

    def test_dry_run_prints_the_plan_and_asks_nothing(self):
        site = self.site()
        self.read_pages(site)
        del site.requested[:]
        out, err, failure = self.run_command(site, "--dry-run")
        self.assertEqual((err, failure, site.requested), ("", "", []))
        for words in ("amendment sheets listed: 2", "to ask of the site: 2, about 0 min 4 s", "dry run: nothing was requested and nothing was written"):
            self.assertIn(words, out)
        self.assertFalse((Path(self.archive_dir) / "var" / "bulk").exists())

    def test_command_reports_counts_writes_a_log_and_succeeds_when_everything_was_read(self):
        site = self.site()
        self.read_pages(site)
        out, err, failure = self.run_command(site)
        self.assertEqual((err, failure), ("", ""))
        self.assertIn("sheets gone through: 2", out)
        self.assertIn("sheets read in this run: full: 2, part: 0, refused: 0; amendments read: 3, not read: 0", out)
        log = next((Path(self.archive_dir) / "var" / "bulk").glob("56K-amendments-*.jsonl"))
        self.assertEqual([json.loads(line)["code"] for line in log.read_text(encoding="utf-8").splitlines()], ["56K0007002", "56K0007005"])

    def test_command_ends_with_an_error_when_something_was_not_read_and_not_on_a_limit(self):
        site = self.site(**{"56K0007005": sheet_pdf(3, target="Wat de bepaling betreft")})
        self.read_pages(site)
        out, err, failure = self.run_command(site, "--limit", "1")
        self.assertEqual((failure, err), ("", ""))
        self.assertIn("stopped: the limit of 1 sheets was reached", out)
        out, err, failure = self.run_command(site)
        self.assertIn("1 sheet(s) gave no amendment and 0 were read in part (1 amendment(s) not read); see the log", failure)
        out, err, failure = self.run_command(site, "--from", "0")
        self.assertIn("legislature must be", failure)
