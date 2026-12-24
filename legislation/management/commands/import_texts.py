from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from legislation.bulktexts import OUTCOMES, PROBLEMS, import_texts
from sources.bulk import jsonl_logger


class Command(BaseCommand):
    help = ("For dossiers read in bulk that list an adopted text: fetch the PDF of the main document and of each adopted text "
            "from the Chamber's site, one request per pause the site asks for, and store their text. Safe to stop and run "
            "again: a document already stored, or whose PDF is already in the archive, is not requested again. An answer that "
            "was not a PDF, or was over the size limit, is asked for again on the next run.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=99999, help="last dossier number (default: all)")
        parser.add_argument("--limit", type=int, default=0, help="go through at most this many dossiers that have an adopted text (0 = all)")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-not-pdf", type=int, default=10, help="stop after this many answers in a row that are not PDF files (0 = never)")
        parser.add_argument("--refetch-unreadable", action="store_true", help="ask the site again for documents whose archived PDF cannot be read (a damaged download)")

    def handle(self, *args, legislature, first, last, limit, stop_after_failures, stop_after_not_pdf, refetch_unreadable, **options):
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-texts-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in PROBLEMS:
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        try:
            report = import_texts(legislature, first, last, limit=limit, stop_after_failures=stop_after_failures,
                                  stop_after_not_pdf=stop_after_not_pdf, refetch_unreadable=refetch_unreadable, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"dossiers gone through: {report.dossiers}; with a case file, skipped: {report.curated}")
        self.stdout.write("documents: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES))
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        if any(report.counts[name] for name in PROBLEMS):
            raise CommandError(f"{report.counts['unreadable']} PDF(s) could not be read as text, {report.counts['not-pdf']} answer(s) were not PDF files "
                               f"and {report.counts['failed']} request(s) failed; see the log")
