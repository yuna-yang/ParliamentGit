from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from legislation.bulkamendments import OUTCOMES, PROBLEMS, STATES, import_amendments, plan
from sources.bulk import jsonl_logger


class Command(BaseCommand):
    help = ("For dossiers read in bulk: fetch the PDF of every document the dossier page lists as an amendment sheet, one "
            "request per pause the site asks for, store its text and read the amendments printed on it. The readings are "
            "stored as made by software; what could not be read is stored as not read, with the reason. Safe to stop and "
            "run again: a sheet that is up to date is skipped, and a PDF already in the archive is not requested again. "
            "Dossiers with a case file are not touched. Ends with an error when a file could not be obtained or read, or "
            "when an amendment or a whole sheet could not be read: the log names each.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=99999, help="last dossier number (default: all)")
        parser.add_argument("--limit", type=int, default=0, help="ask the site for, or read the stored text of, at most this many sheets (0 = all); sheets that are up to date, "
                                 "or for which nothing can be done, are not counted")
        parser.add_argument("--dry-run", action="store_true", help="print how many sheets would be read and how long the requests take; ask nothing, write nothing")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-not-pdf", type=int, default=10, help="stop after this many answers in a row that are not PDF files (0 = never)")
        parser.add_argument("--refetch-unreadable", action="store_true", help="ask the site again for sheets whose archived PDF cannot be read (a damaged download)")
        parser.add_argument("--archive-only", action="store_true", help="make no request at all: a sheet whose copy is in the archive is read from there (after a change of the "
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
            self.stdout.write(f"amendment sheets listed: {found['sheets']} (dossiers with a case file, skipped: {found['curated']})")
            self.stdout.write(f"up to date: {found['fresh']}; beyond the limit of this run: {found['beyond-limit']}")
            self.stdout.write(f"to read again from the stored text, no request: {found['reread']}")
            self.stdout.write(f"to read from a copy in the archive, no request: {found['archive']}")
            self.stdout.write(f"to ask of the site: {found['request']}, about {minutes} min {seconds} s at one request per "
                              f"{settings.SOURCE_FETCH_MIN_INTERVAL:g} s"
                              + ("; --archive-only: none is requested, they are counted as waiting" if archive_only else ""))
            self.stdout.write(f"not asked for: {found['no-file']} without a file on the dossier page, {found['too-large']} listed as larger "
                              f"than {settings.SOURCE_FETCH_MAX_BYTES // 1024} kB")
            self.stdout.write("dry run: nothing was requested and nothing was written")
            return
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-amendments-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in PROBLEMS:
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        try:
            report = import_amendments(legislature, first, last, limit=limit, stop_after_failures=stop_after_failures,
                                       stop_after_not_pdf=stop_after_not_pdf, refetch_unreadable=refetch_unreadable,
                                       archive_only=archive_only, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"sheets asked for or read: {report.documents}; dossiers with a case file, skipped: {report.curated}")
        self.stdout.write("documents: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES)
                          + (f"; waiting for a run that may ask the site: {report.waiting}" if archive_only else ""))
        self.stdout.write("sheets read in this run: " + ", ".join(f"{name}: {report.states[name]}" for name in STATES)
                          + f"; amendments read: {report.amendments_read}, not read: {report.amendments_not_read}")
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        problems = sum(report.counts[name] for name in PROBLEMS)
        unread = report.states["part"] + report.states["refused"]
        if problems or unread:
            raise CommandError(f"{report.counts['unreadable']} PDF(s) could not be read as text, {report.counts['not-pdf']} answer(s) were not PDF files, "
                               f"{report.counts['failed']} request(s) failed; {report.states['refused']} sheet(s) gave no amendment and "
                               f"{report.states['part']} were read in part ({report.amendments_not_read} amendment(s) not read); see the log")
