from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from legislation.bulktexts import OUTCOMES, PROBLEMS, READ_SECONDS, SCOPES, import_texts, plan
from sources.bulk import jsonl_logger


class Command(BaseCommand):
    help = ("For dossiers read in bulk that list an adopted text: fetch the PDF of the main document and of each adopted text "
            "from the Chamber's site, one request per pause the site asks for, and store their text. Safe to stop and run "
            "again: a document already stored, or whose PDF is already in the archive, is not requested again. An answer that "
            "was not a PDF, or was over the size limit, is asked for again on the next run. With --scope main: the main "
            "document of every dossier whose main document has no current text, whether or not it lists an adopted text; "
            "bills first, then other proposals, then the rest, the newest dossier first in each group.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first dossier number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=99999, help="last dossier number (default: all)")
        parser.add_argument("--scope", choices=SCOPES, default="adopted",
                            help="adopted (default): main document and adopted texts of dossiers that list an adopted text; "
                                 "main: the main document of every dossier")
        parser.add_argument("--limit", type=int, default=0,
                            help="go through at most this many dossiers that have an adopted text; with --scope main: make at most "
                                 "this many requests to the site (0 = no limit)")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-not-pdf", type=int, default=10, help="stop after this many answers in a row that are not PDF files (0 = never)")
        parser.add_argument("--refetch-unreadable", action="store_true", help="ask the site again for documents whose archived PDF cannot be read (a damaged download)")
        parser.add_argument("--archive-only", action="store_true", help="make no request at all: a document whose copy is in the archive is read from there (after a change of the "
                                 "extractor or of the reader), the others are counted as waiting and left as they are")
        parser.add_argument("--dry-run", action="store_true", help="print how many documents would be obtained, how many of them asked of the site and "
                                 "how long that takes; ask nothing, write nothing")

    def handle(self, *args, legislature, first, last, limit, stop_after_failures, stop_after_not_pdf, refetch_unreadable, scope, archive_only,
               dry_run, **options):
        if archive_only and refetch_unreadable:
            raise CommandError("--archive-only makes no request: it does not go with --refetch-unreadable")
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-texts-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry["outcome"] in PROBLEMS:
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        def announce(plan, policy) -> None:
            # The limit of the scope "adopted" counts dossiers and is applied by plan_adopted; that of "main" counts requests.
            per_run = limit if scope == "main" else 0
            again = plan.archived if refetch_unreadable else 0
            requests = 0 if archive_only else plan.requests(per_run, again)
            minutes = 0 if archive_only else plan.seconds(policy, per_run, again) / 60
            if scope == "main":
                self.stdout.write(f"main documents to obtain: {len(plan.documents)} (already current: {plan.fresh}; of dossiers with a case file, not touched: {plan.curated})")
            else:
                self.stdout.write(f"documents to obtain: {len(plan.documents)} in {plan.dossiers} dossier(s) that list an adopted text (already current: "
                                  f"{plan.fresh}; dossiers with a case file, not touched: {plan.curated}; dossiers beyond the limit of this run: {plan.beyond_limit})")
            if archive_only:
                self.stdout.write(f"  to be requested from the site: {plan.to_request} (--archive-only: none is requested, they are counted as waiting)")
            else:
                self.stdout.write(f"  to be requested from the site: {plan.to_request} (this run: at most {requests}"
                                  + (f", the limit is {limit})" if per_run else ")"))
            self.stdout.write(f"  with a copy in the archive, read without a request: {plan.archived}"
                              + (" (with --refetch-unreadable each of them that cannot be read is requested again: up to "
                                 f"{again} more request{'' if again == 1 else 's'}, counted in this run's number and duration)" if again else ""))
            self.stdout.write(f"  listed over the size limit of {policy.max_bytes // 1024} kB, not requested: {plan.too_large}")
            self.stdout.write(f"  without a file on the dossier page: {plan.no_file}")
            self.stdout.write(f"estimated duration of the requests: {minutes:.0f} minute{'' if round(minutes) == 1 else 's'} "
                              f"({requests} x ({policy.min_interval:g} s pause + about {READ_SECONDS:g} s to download, read and store a document))")
            self.stdout.flush()

        if dry_run:
            try:
                announce(*plan(legislature, first, last, scope=scope, limit=limit))
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write("dry run: nothing was requested and nothing was written")
            return
        try:
            report = import_texts(legislature, first, last, limit=limit, stop_after_failures=stop_after_failures, scope=scope,
                                  stop_after_not_pdf=stop_after_not_pdf, refetch_unreadable=refetch_unreadable, archive_only=archive_only,
                                  log=log, announce=announce)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        what = "main documents" if scope == "main" else "dossiers"
        self.stdout.write(f"{what} gone through: {report.dossiers}; with a case file, skipped: {report.curated}")
        self.stdout.write("documents: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES)
                          + (f"; waiting for a run that may ask the site: {report.waiting}" if archive_only else ""))
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        if any(report.counts[name] for name in PROBLEMS):
            raise CommandError(f"{report.counts['unreadable']} PDF(s) could not be read as text, {report.counts['not-pdf']} answer(s) were not PDF files "
                               f"and {report.counts['failed']} request(s) failed; see the log")
