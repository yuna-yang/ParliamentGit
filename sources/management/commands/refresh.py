import math
import signal
import threading
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from sources import checkin
from sources.bulk import jsonl_logger
from sources.refresh import LockAlive, RefreshLocked, clear_stale_lock, nights, run_refresh


class Command(BaseCommand):
    help = ("The scheduled refresh: read the dossier pages of a legislature that may have changed at the Chamber's site, "
            "load what changed and record it. Bounded by a number of requests; safe to run every night, and to run again "
            "after a stop. Dossiers with a case file are skipped. Exits with an error when a step failed.")

    def add_arguments(self, parser):
        parser.add_argument("legislature", type=int, help="e.g. 56")
        parser.add_argument("--max-requests", type=int, default=None, help=(
            f"the most requests this run may make, pages and PDFs together (default REFRESH_MAX_REQUESTS = {settings.REFRESH_MAX_REQUESTS})"))
        parser.add_argument("--stop-after-missing", type=int, default=20, help=(
            "numbers above the highest stored one are tried until this many in a row do not exist (default 20)"))
        parser.add_argument("--gap-window", type=int, default=200, help=(
            "numbers that are not stored are tried again when they lie at most this far below the highest stored one (default 200; 0 = none)"))
        parser.add_argument("--stop-after-failures", type=int, default=5, help="stop fetching after this many failed requests in a row (0 = never)")
        parser.add_argument("--stop-after-unreadable", type=int, default=10, help=(
            "stop fetching after this many pages in a row that are not readable dossier pages (0 = never)"))
        parser.add_argument("--clear-stale-lock", action="store_true", help=(
            "do not refresh: close a run that was killed and still blocks new runs. Refused while that run gave a sign of life in the last 10 minutes"))

    def handle(self, *args, legislature, max_requests, stop_after_missing, gap_window, stop_after_failures, stop_after_unreadable,
               clear_stale_lock: bool, **options):
        if clear_stale_lock:
            return self.clear()
        max_requests = settings.REFRESH_MAX_REQUESTS if max_requests is None else max_requests
        log_path = Path(settings.BASE_DIR) / "var" / "bulk" / f"{legislature}K-refresh-{timezone.now():%Y%m%dT%H%M%S}.jsonl"
        write = None

        def log(entry: dict) -> None:
            nonlocal write
            write = write or jsonl_logger(log_path)  # the file appears with the first line, not for a run that is refused
            write(entry)
            if entry["outcome"] in ("unreadable", "failed", "not-pdf"):
                self.stderr.write(f"{entry['code']}: {entry['outcome']}: {entry['message']}")

        def complain(message: str) -> None:  # the monitor being unreachable is said, and changes nothing else
            self.stderr.write(message)

        def stop(signum, frame):  # "docker stop" and systemd ask with SIGTERM: end as on Ctrl-C, so the run row is closed
            raise KeyboardInterrupt

        # Python is process 1 in the container, where a signal without a handler is ignored and the process is killed
        # ten seconds later with its run left open. A handler can only be set in the main thread.
        previous = signal.signal(signal.SIGTERM, stop) if threading.current_thread() is threading.main_thread() else None
        checkin.ping("/start", report=complain)
        try:
            run = run_refresh(legislature, max_requests=max_requests, stop_after_missing=stop_after_missing, gap_window=gap_window,
                              stop_after_failures=stop_after_failures, stop_after_unreadable=stop_after_unreadable, log=log)
        except (ValueError, RefreshLocked) as exc:  # nothing was requested or written
            checkin.ping("/fail", report=complain)
            raise CommandError(str(exc)) from exc
        except BaseException:  # recorded on the run row by run_refresh; the monitor hears that the run failed
            checkin.ping("/fail", report=complain)
            raise
        finally:
            if previous is not None:
                signal.signal(signal.SIGTERM, previous)
        self.report(run, log_path)
        checkin.ping("/fail" if run.error else "", report=complain)
        if run.error:
            raise CommandError(run.error)

    def clear(self) -> None:
        try:
            run = clear_stale_lock()
        except (LookupError, LockAlive) as exc:
            raise CommandError(str(exc.args[0])) from exc
        self.stdout.write(f"closed the run that started {run.started_at:%Y-%m-%d %H:%M} UTC; a new refresh can start now")

    def report(self, run, log_path: Path) -> None:
        counts, out = run.counts, self.stdout.write
        took = run.ended_at - run.started_at
        out(f"requests made: {run.requests} of at most {run.max_requests}, in {math.ceil(took.total_seconds() / 60)} minute(s)")
        for step, label in (("numbers", "numbers not stored before"), ("pages", "stored dossiers compared with the site"), ("texts", "texts")):
            shown = ", ".join(f"{name}: {n}" for name, n in counts[step].items() if n)
            out(f"{label}: {shown or 'none'}")
        out("changes recorded: " + (", ".join(f"{kind}: {n}" for kind, n in sorted(counts["events"].items())) or "none"))
        if counts["summary"]:
            out("change summary: " + ", ".join(f"{name}: {n}" for name, n in counts["summary"].items()))
        open_now = counts["candidates"]["open"]
        asked = sum(n for name, n in counts["pages"].items() if name != "curated")  # every outcome but "curated" cost a request
        line = f"{open_now} dossier(s) not final, {counts['candidates']['final']} final and not asked for"
        if not run.stopped:
            line += "; every open dossier was gone through in this run"
        elif run.requests < run.max_requests:
            # Stopped on trouble with requests to spare: how far a run gets says nothing about a normal night.
            line += (f"; this run stopped before it had gone through the open dossiers ({asked} stored page(s) asked for): "
                     "the next runs go on with the ones asked for longest ago")
        else:
            # What this run spent on anything else than stored pages comes back every night in about the same size.
            per_run = run.max_requests - (run.requests - asked)
            needed = nights(open_now, per_run)
            line += (f"; at {per_run} page(s) a run, every open dossier is revisited within {needed} run(s)" if needed is not None
                     else "; this run asked for no stored page: raise --max-requests")
        out(line)
        if run.stopped:
            out(f"stopped: {run.stopped}")
        if any(counts[step].values() for step in ("numbers", "pages", "texts")):
            out(f"log: {log_path}")
