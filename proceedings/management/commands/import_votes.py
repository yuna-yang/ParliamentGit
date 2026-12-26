from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from proceedings.bulkvotes import OUTCOMES, PROBLEMS, ListUnavailable, import_votes, plan
from sources.bulk import jsonl_logger


def _numbers(numbers) -> str:
    found = sorted(set(numbers))
    return ", ".join(map(str, found[:40])) + (f" and {len(found) - 40} more" if len(found) > 40 else "")


class Command(BaseCommand):
    help = ("Read every vote of the plenary sittings of a legislature: ask the Chamber's site for its list of sittings (one request), "
            "then for the integral report of each sitting, one request per pause the site asks for, and store each vote the report "
            "numbers with its counts, its names and the questions put to it as printed. The readings are stored as made by software; "
            "a vote that could not be read is stored as not read, with the reason and without names. Safe to stop and run again: a "
            "sitting that is up to date is skipped, and a report already in the archive is not requested again unless the list prints "
            "another state for it. A file that was refused (not the report asked for) is asked for again by the next run. Sittings read "
            "for a case file are not touched. Ends with an error when the list or a report could not be obtained, and for as long as, "
            "in the range given, a file is stored as refused or a vote as not read, whichever run stored it: a second run does not end "
            "clean while they are. A vote that is not read is read again only by a newer reader, when the Chamber lists another state "
            "for the report, or with --refetch.")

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
                if found["refused"]:
                    self.stdout.write(f"of those, refused by an earlier run and asked for again: {found['refused']}")
                if found["refused"] or found["not-read"]:
                    self.stdout.write(f"votes stored as not read in the range: {found['not-read']}; a run ends with an error while a vote is not read "
                                      "or a file is refused")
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
            raise CommandError(f"{exc}; no report was asked for. A list stored earlier is not used for requests; --archive-only reads, without any "
                               "request, the reports whose copy is stored, from the list as stored") from exc
        self.stdout.write(f"sittings listed for legislature {legislature}: {report.listed}")
        if list_only:
            self.stdout.write("the list is stored; no report was asked for")
            return
        self.stdout.write("sittings in the range: " + ", ".join(f"{name}: {report.counts[name]}" for name in OUTCOMES)
                          + (f"; waiting for a run that may ask the site: {report.waiting}" if archive_only else ""))
        self.stdout.write(f"reports asked of the site: {report.requests}; votes read: {report.votes_read}, "
                          + (f"annulled as the report states: {report.votes_annulled}, " if report.votes_annulled else "") + f"not read: {report.votes_not_read}; "
                          f"questions: {report.questions}; ballots: {report.ballots}; notes of the reader: {report.notes}")
        if report.votes_no_quorum or report.votes_conflicts or report.votes_names_not_printed or report.questions_not_read:
            self.stdout.write(f"of the votes read: quorum not reached: {report.votes_no_quorum}, printed twice differently (both values kept): "
                              f"{report.votes_conflicts}, names not printed by the report: {report.votes_names_not_printed}; "
                              f"questions of which a part is not read: {report.questions_not_read}")
        self.stdout.write(f"log: {log_path}")
        if report.stopped:
            self.stdout.write(f"stopped: {report.stopped}")
        refused, unread = report.stored_refused or [], report.stored_not_read or []
        if report.stored_refused is not None:
            write({"stored_for_the_range": {"refused": [{"sitting": n, "reason": reason} for n, reason in refused],
                                            "not_read": [{"sitting": s, "vote": v, "reason": reason} for s, v, reason in unread]},
                   "at": timezone.now().isoformat(timespec="seconds")})
        if refused:
            self.stdout.write(f"stored for the range, by this run or an earlier one: {len(refused)} file(s) not taken for the report of their sitting, "
                              f"sitting(s) {_numbers(n for n, _ in refused)}; the next run asks the site for them again")
        if unread:
            self.stdout.write(f"stored for the range, by this run or an earlier one: {len(unread)} vote(s) not read, in sitting(s) "
                              f"{_numbers(s for s, _, _ in unread)}; the reason of each is on the page of its sitting. They are read again by a newer "
                              "reader, when the Chamber lists another state for the report, or with --refetch --from N --to N")
        if report.stopped and not report.limit_reached:
            raise CommandError(report.stopped)
        if report.counts["failed"] or refused or unread:
            raise CommandError(f"in this run {report.counts['failed']} report(s) could not be obtained; stored for the range: {len(refused)} file(s) "
                               f"not taken for the report of their sitting, {len(unread)} vote(s) not read; see the log and the pages of the sittings")
