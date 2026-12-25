from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sources.bulk import REPARSE_OUTCOMES, jsonl_logger, reparse_legislature
from sources.fiche import PARSER_VERSION


class Command(BaseCommand):
    help = ("Read the stored copies of a legislature's dossier pages again with the current parser. Makes no request; run it "
            "after the page parser changes. Only dossiers whose records differ are written, each in its own transaction. "
            "Dossiers with a case file are left alone. Safe to run again: a second run changes nothing.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=99999, help="last dossier number (default: all)")
        parser.add_argument("--dry-run", action="store_true", help="report what would change; write nothing to the database")

    def handle(self, *args, legislature, first, last, dry_run, **options):
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-reparse-{timezone.now():%Y%m%dT%H%M%S%f}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in ("unreadable", "failed"):
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        try:
            report = reparse_legislature(legislature, first, last, dry_run=dry_run, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        counts = report.counts
        if not sum(counts.values()) and not report.stopped:  # a mistyped legislature must not look like a clean run
            numbers = "" if (first, last) == (1, 99999) else f" with a number from {first} to {last}"
            raise CommandError(f"no stored dossier of legislature {legislature}{numbers}: nothing was examined and no log was written")
        self.stdout.write(f"{'dry run, nothing written. ' if dry_run else ''}{PARSER_VERSION}: {sum(counts.values())} dossiers examined; "
                          + ", ".join(f"{name}: {counts[name]}" for name in REPARSE_OUTCOMES))
        for name, n in sorted(report.fields.items(), key=lambda item: (-item[1], item[0])):
            self.stdout.write(f"  {name}: {n} dossier(s) {'would change' if dry_run else 'changed'}")
        if log_path.is_file():  # written when the first dossier is examined; a run stopped before that leaves none
            self.stdout.write(f"log: {log_path}")
        if report.stopped:
            raise CommandError(report.stopped)
        if counts["unreadable"] or counts["failed"]:
            raise CommandError(f"{counts['unreadable']} stored page(s) could not be read by the parser and {counts['failed']} dossier(s) "
                               "could not be handled; they keep their records, see the log")
