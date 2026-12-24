from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sources.bulk import OUTCOMES, import_legislature, jsonl_logger


class Command(BaseCommand):
    help = ("Read the dossier pages of a legislature from the Chamber's site, one request per pause the site asks for. "
            "Dossiers with a case file are skipped. Safe to stop and run again: pages read recently are not fetched twice.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=9999, help="last dossier number (default 9999; the run stops earlier at the end of the numbering)")
        parser.add_argument("--refresh-days", type=int, default=30, help="skip dossiers whose page was read within this many days (0 = read all again)")
        parser.add_argument("--stop-after-missing", type=int, default=40, help="stop after this many missing numbers in a row (0 = never)")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-unreadable", type=int, default=10, help="stop after this many pages in a row that are not readable dossier pages (0 = never)")

    def handle(self, *args, legislature, first, last, refresh_days, stop_after_missing, stop_after_failures, stop_after_unreadable, **options):
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-{timezone.now():%Y%m%dT%H%M%S}.jsonl"

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in ("unreadable", "failed"):
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        write = jsonl_logger(log_path)
        try:
            report = import_legislature(legislature, first, last, refresh_days=refresh_days, stop_after_missing=stop_after_missing,
                                        stop_after_failures=stop_after_failures, stop_after_unreadable=stop_after_unreadable, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES))
        self.stdout.write(f"last number tried: {report.last_number}; log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped.startswith(("interrupted", "the database")):
            raise CommandError(report.stopped)
        if report.counts["failed"] or report.counts["unreadable"]:
            raise CommandError(f"{report.counts['unreadable']} page(s) could not be read by the parser and {report.counts['failed']} request(s) failed; see the log")
