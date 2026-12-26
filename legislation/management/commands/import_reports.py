from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from legislation.bulkreports import OUTCOMES, PROBLEMS, STATES, UNREAD, import_reports, plan
from sources.bulk import jsonl_logger


class Command(BaseCommand):
    help = ("For dossiers read in bulk that have a comparison: fetch the PDF of every document the dossier page lists as a "
            "committee report, one request per pause the site asks for, store its text and read from it the passages printed "
            "under an article heading and the sentences that print a vote of the committee. The readings are stored as made "
            "by software. Safe to stop and run again: a report that is up to date is skipped, and a PDF already in the archive "
            "is not requested again. Dossiers with a case file are not touched. Ends with an error when a file could not be "
            "obtained or read, or when article headings of a report were left unread: the log names each.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=99999, help="last dossier number (default: all)")
        parser.add_argument("--limit", type=int, default=0, help="ask the site for, or read the stored text of, at most this many reports (0 = all); reports that are up to "
                                 "date, or for which nothing can be done, are not counted")
        parser.add_argument("--dry-run", action="store_true", help="print how many reports would be read and how long the requests take; ask nothing, write nothing")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-not-pdf", type=int, default=10, help="stop after this many answers in a row that are not PDF files (0 = never)")
        parser.add_argument("--refetch-unreadable", action="store_true", help="ask the site again for reports whose archived PDF cannot be read (a damaged download)")
        parser.add_argument("--archive-only", action="store_true", help="make no request at all: a report whose copy is in the archive is read from there (after a change of the "
                                 "extractor or of the reader), the others are counted as waiting and left as they are")

    def handle(self, *args, legislature, first, last, limit, dry_run, stop_after_failures, stop_after_not_pdf, refetch_unreadable, archive_only,
               **options):
        if archive_only and refetch_unreadable:
            raise CommandError("--archive-only makes no request: it does not go with --refetch-unreadable")
        if dry_run:
            try:
                found = plan(legislature, first, last, limit=limit, archive_only=archive_only)
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
            minutes, seconds = divmod(found["seconds"], 60)
            self.stdout.write(f"committee reports listed for {found['dossiers']} dossier(s) with a comparison: {found['reports']} "
                              f"(dossiers with a case file, skipped: {found['curated']})")
            self.stdout.write(f"up to date: {found['fresh']}; beyond the limit of this run: {found['beyond-limit']}")
            self.stdout.write(f"to read again from the stored text, no request: {found['reread']}")
            self.stdout.write(f"to read from a copy in the archive, no request: {found['archive']}")
            self.stdout.write(f"to ask of the site: {found['request']} request(s), about {minutes} min {seconds} s at one request per "
                              f"{settings.SOURCE_FETCH_MIN_INTERVAL:g} s"
                              + ("; --archive-only: none is requested, they are counted as waiting" if archive_only else ""))
            self.stdout.write(f"not asked for: {found['no-file']} without a file on the dossier page, {found['too-large']} listed as larger "
                              f"than {settings.SOURCE_FETCH_MAX_BYTES // 1024} kB")
            self.stdout.write("dry run: nothing was requested and nothing was written")
            return
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-reports-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in PROBLEMS:
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        try:
            report = import_reports(legislature, first, last, limit=limit, stop_after_failures=stop_after_failures,
                                    stop_after_not_pdf=stop_after_not_pdf, refetch_unreadable=refetch_unreadable,
                                    archive_only=archive_only, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"reports asked for or read: {report.documents}; dossiers with a case file, skipped: {report.curated}")
        self.stdout.write("documents: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES)
                          + (f"; waiting for a run that may ask the site: {report.waiting}" if archive_only else ""))
        self.stdout.write("reports read in this run: " + ", ".join(f"{name}: {report.states[name]}" for name in STATES)
                          + f"; passages under an article heading: {report.passages} (of which {report.listed_only} with a numbering that is not established), "
                          f"vote sentences: {report.votes}")
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        problems = sum(report.counts[name] for name in PROBLEMS)
        unread = sum(report.states[name] for name in UNREAD)
        if problems or unread:
            raise CommandError(f"{report.counts['unreadable']} PDF(s) could not be read as text, {report.counts['not-pdf']} answer(s) were not PDF files, "
                               f"{report.counts['failed']} request(s) failed; in {report.states['refused']} report(s) the discussion of the articles could not be "
                               f"read and {report.states['part']} were read in part; see the log")
