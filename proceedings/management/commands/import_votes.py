from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from proceedings.bulkvotes import OUTCOMES, PROBLEMS, ListUnavailable, import_votes, plan
from sources.bulk import jsonl_logger


class Command(BaseCommand):
    help = ("Read every vote of the plenary sittings of a legislature: ask the Chamber's site for its list of sittings (one request), "
            "then for the integral report of each sitting, one request per pause the site asks for, and store each vote the report "
            "numbers with its counts, its names and the questions it settled as printed. The readings are stored as made by software; "
            "a vote that could not be read is stored as not read, with the reason and without names. Safe to stop and run again: a "
            "sitting that is up to date is skipped, and a report already in the archive is not requested again unless the list prints "
            "another state for it. Sittings read for a case file are not touched. Ends with an error when the list or a report could "
            "not be obtained, a file was not the report asked for, or a vote was not read: the log names each.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--from", dest="first", type=int, default=1, help="first sitting number (default 1)")
        parser.add_argument("--to", dest="last", type=int, default=9999, help="last sitting number (default: all)")
        parser.add_argument("--limit", type=int, default=0, help="ask the site for at most this many reports (0 = all); the request for the list and "
                                 "reports read from the archive are not counted")
        parser.add_argument("--dry-run", action="store_true", help="print, from the list as last stored, how many reports would be asked for and how long "
                                 "that takes; ask nothing, write nothing")
        parser.add_argument("--list-only", action="store_true", help="ask for the list of sittings and store it (one request), read no report; a dry run after it is exact")
        parser.add_argument("--archive-only", action="store_true", help="make no request at all: use the list as stored and read only the reports whose copy is "
                                 "in the archive (after a change of the reader); the other sittings are counted as waiting")
        parser.add_argument("--refetch", action="store_true", help="ask the site again for every report in the range, also when a copy is in the archive")
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-refused", type=int, default=5, help="stop after this many answers in a row that are not the report asked for (0 = never)")

    def handle(self, *args, legislature, first, last, limit, dry_run, list_only, archive_only, refetch, stop_after_failures, stop_after_refused, **options):
        if dry_run:
            try:
                found = plan(legislature, first, last, limit=limit, refetch=refetch)
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
            pause = f"{found['pause']:g} s"
            if found["listed"] is None:
                self.stdout.write(f"no list of the sittings of legislature {legislature} is stored: a run asks for the list first (1 request) and then for "
                                  f"every report it lists that is not in the archive, one per {pause}. How many that is, is known once the list is stored: "
                                  f"run import_votes {legislature} --list-only (1 request), then this dry run again.")
            else:
                minutes, seconds = divmod(found["seconds"], 60)
                self.stdout.write(f"sittings listed in the range, by the list as stored on {found['list_read_at']:%Y-%m-%d %H:%M} UTC: {found['listed']}")
                self.stdout.write(f"read for a case file, not touched: {found['curated']}; report not available yet by the list: {found['not-available']}")
                self.stdout.write(f"up to date: {found['fresh']}; to read from a copy in the archive, no request: {found['archive']}")
                self.stdout.write(f"to ask of the site: 1 list and {found['request']} report(s), about {minutes} min {seconds} s at one request per {pause}"
                                  f"; beyond the limit of this run: {found['beyond-limit']}")
                self.stdout.write("the run reads the list again first, so it may find sittings added since")
            self.stdout.write("dry run: nothing was requested and nothing was written")
            return
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-votes-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = jsonl_logger(log_path)

        def log(entry: dict) -> None:
            write(entry)
            if entry.get("outcome") in PROBLEMS:
                self.stderr.write(f"sitting {entry['sitting']}: {entry['outcome']}: {entry['message']}")
            for vote in (entry.get("votes") or {}).get("not_read", []):
                self.stderr.write(f"sitting {entry['sitting']} vote {vote['vote']}: not read: {vote['reason']}")

        try:
            report = import_votes(legislature, first, last, limit=limit, refetch=refetch, list_only=list_only, archive_only=archive_only,
                                  stop_after_failures=stop_after_failures,
                                  stop_after_refused=stop_after_refused, log=log)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        except ListUnavailable as exc:
            raise CommandError(f"{exc}; no report was asked for") from exc
        self.stdout.write(f"sittings listed for legislature {legislature}: {report.listed}")
        if list_only:
            self.stdout.write("the list is stored; no report was asked for")
            return
        self.stdout.write("sittings in the range: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES)
                          + (f"; waiting for a run that may ask the site: {report.waiting}" if archive_only else ""))
        self.stdout.write(f"reports asked of the site: {report.requests}; votes read: {report.votes_read}, not read: {report.votes_not_read}; "
                          f"questions: {report.questions}; ballots: {report.ballots}")
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        if report.counts["refused"] or report.counts["failed"] or report.votes_not_read:
            raise CommandError(f"{report.counts['failed']} report(s) could not be obtained, {report.counts['refused']} file(s) were not taken for the "
                               f"report of their sitting, {report.votes_not_read} vote(s) were not read; see the log")
