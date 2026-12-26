"""The scheduled refresh: one bounded run that finds what changed at the Chamber, loads it and records it.

A run goes through three fetching steps, in this order, with one budget of requests for all of them:

1. texts owed: documents that print a version of the text of a dossier an earlier refresh wrote, and the main
   document of a dossier without an adopted text, whose file was never obtained (the budget ran out, or the request
   failed). One that failed goes behind those never asked for, and a row of failed requests here ends this step
   only, so files that keep failing cannot keep the numbers and the open dossiers waiting;
2. numbers that are not stored: the ones just below the highest stored number, then upward until a row of numbers
   does not exist;
3. stored dossiers that are not final (`is_final`), the one asked for longest ago first. A page that failed or could
   not be read was asked for too: it goes to the back like the others, so pages that keep failing cannot keep the
   rest waiting.

A page whose content is the stored copy's adds nothing but the time of the comparison. A page that changed is written
through the same code as a page import, its version documents are read with the bulk text step, and every difference
between the dossier's stored rows before and after is recorded as a ChangeEvent in the transaction that wrote it.
Nothing is inferred, and a change of software is not a change at the source: rows made by an older page parser are
first read again from the stored copy, and versions are first brought up to the current finder, without events.

A dossier with a case file is never touched (`sources.bulk.curated_reason`). A step that fails leaves that dossier or
document as it was, opens a review item, and the run goes on. The changed paragraphs of a dossier (work item 19) are
counted right after it is written; what a run that did not finish left uncounted is counted when the next one starts.
Each run is one RefreshRun row; the row without an end is the lock.
"""
from __future__ import annotations

import importlib.util
import math
from contextlib import contextmanager
from datetime import timedelta
from typing import Callable

from django.db import Error as DatabaseError
from django.db import IntegrityError, InterfaceError, OperationalError, transaction
from django.db.models import Max, Q
from django.utils import timezone

from .archive import ArchiveError
from .bulk import PAGE_KIND, _Curated, _DatabaseLost, _page_state, _reparse_one, curated_reason, page_changes, page_only_manifest
from .fetch import FetchError, FetchPolicy
from .importer import HANDLERS, ImportErrorReport, ImportResult, acquire, write_parsed
from .models import ChangeEvent, Document, Dossier, RefreshRun, ReviewItem, SourceSnapshot

# ---------------------------------------------------------------- which dossiers are final

# Statuses as the Dutch dossier page prints them (counted in legislature 56 on 2026-12-25: 43, 7 and 38 dossiers).
FINAL_ALONE = frozenset({"VERWORPEN KAMER", "INGETROKKEN KAMER", "ZONDER VOORWERP KAMER"})
ADOPTED = "AANGENOMEN KAMER"
SENATE_DONE = frozenset({"AANGENOMEN SENAAT", "BEEINDIGD SENAAT"})


def is_final(status_labels, gazette_published_on) -> bool:
    """True when nothing more is expected on the dossier page, by what the page prints: rejected, withdrawn or without
    object in the Chamber; or adopted (and, where the Senate is named, adopted or ended there) and published in the
    Official Gazette. Everything else is open and is compared again: no status printed, pending in either house,
    adopted and not published (a resolution never is), and any status that is not listed here. An unknown status is
    never taken for final: that mistake would leave a page stale without anyone noticing."""
    labels = [" ".join(str(label).split()) for label in status_labels]
    if len(labels) == 1 and labels[0] in FINAL_ALONE:
        return True
    if labels and labels[0] == ADOPTED and gazette_published_on is not None:
        return len(labels) == 1 or (len(labels) == 2 and labels[1] in SENATE_DONE)
    return False


def nights(open_dossiers: int, pages_per_run: int) -> int | None:
    """In how many runs of this size every open dossier is compared once. None when a run compares no page."""
    if open_dossiers == 0:
        return 0
    return math.ceil(open_dossiers / pages_per_run) if pages_per_run > 0 else None


# ---------------------------------------------------------------- the lock

STALE_AFTER = timedelta(minutes=10)  # one request waits at most 5 s, then 30 s for an answer and 120 s for its body


def _age(delta: timedelta) -> str:
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 60:
        return f"{seconds} s"
    hours, minutes = divmod(seconds // 60, 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


class RefreshLocked(RuntimeError):
    """Another run has no end recorded: it is running, or it was killed. Nothing was requested or written."""

    def __init__(self, run: RefreshRun):
        self.run = run
        super().__init__(
            f"another refresh run is open: started {run.started_at:%Y-%m-%d %H:%M} UTC, last sign of life "
            f"{_age(timezone.now() - run.alive_at)} ago. It is still running, or it was killed. When no refresh process is "
            "running, close it with --clear-stale-lock and start again.")


class LockAlive(RuntimeError):
    """The open run gave a sign of life too recently to be taken for dead."""


def open_run(legislature: int, max_requests: int) -> RefreshRun:
    now = timezone.now()
    try:
        with transaction.atomic():
            return RefreshRun.objects.create(legislature=legislature, started_at=now, alive_at=now, max_requests=max_requests)
    except IntegrityError:
        other = RefreshRun.objects.filter(ended_at__isnull=True).first()
        if other is None:  # not the lock: some other rule of the table was broken
            raise
        raise RefreshLocked(other) from None


def clear_stale_lock() -> RefreshRun:
    """Close the open run, on an operator's explicit request. LookupError when none is open; LockAlive when the open
    one gave a sign of life in the last STALE_AFTER."""
    run = RefreshRun.objects.filter(ended_at__isnull=True).first()
    if run is None:
        raise LookupError("no refresh run is open: there is no lock to clear")
    now = timezone.now()
    silent = now - run.alive_at
    if silent < STALE_AFTER:
        raise LockAlive(f"the open run (started {run.started_at:%Y-%m-%d %H:%M} UTC) gave a sign of life {_age(silent)} ago: it is "
                        f"probably still running. Wait for it or stop that process; a run is closed only after "
                        f"{int(STALE_AFTER.total_seconds() // 60)} minutes without a sign of life.")
    note = (f"closed by an operator with --clear-stale-lock on {now:%Y-%m-%d %H:%M} UTC: the run did not end by itself "
            f"(killed or crashed); last sign of life {run.alive_at:%Y-%m-%d %H:%M} UTC")
    run.ended_at, run.error = now, f"{run.error}; {note}" if run.error else note
    run.save(update_fields=["ended_at", "error"])
    return run


# ---------------------------------------------------------------- what the stored rows say, before and after

MILESTONES = ("submitted_on", "chamber_vote_on", "senate_vote_on", "law_dated_on", "gazette_published_on")
_OTHER_HEADER = ("title", "gazette_number", "extra")
_LISTED = ("type_label", "filed_on", "distributed_on", "body", "number", "is_main", "pdf_url")  # of a newly listed document
SUBJECT_MAX = 200


def versions_state(dossier: Dossier) -> dict:
    """The versions software found for the dossier, by key. An editor's versions are not the refresh's to report."""
    from legislation.models import TextStage

    stages = TextStage.objects.filter(dossier=dossier, origin="detected").select_related("document", "same_as")
    return {s.key: {"label": s.label, "document": s.document.code_raw, "from_anchor": s.from_anchor, "to_anchor": s.to_anchor,
                    "same_as": s.same_as.key if s.same_as_id else "", "evidence_anchor": s.evidence_anchor} for s in stages}


def stored_state(dossier: Dossier) -> dict:
    """Everything the refresh compares for one dossier, read from its stored rows, in a JSON-ready shape."""
    state = _page_state(dossier, dossier.documents.all(), lambda d: d.authors.all(), dossier.stage_events.all())
    state["versions"] = versions_state(dossier)
    return state


def _event(kind: str, subject: str, before, after) -> dict:
    return {"kind": kind, "subject": subject[:SUBJECT_MAX], "before": before, "after": after}


def page_events(before: dict | None, after: dict) -> list[dict]:
    """The differences between a dossier's page rows before and after a write, one event each; what fits no kind of its
    own is gathered in one event "other". before is None for a dossier that was not stored."""
    if before is None:
        return [_event("dossier-new", "", None, {"title": after["title"], "status_labels": after["status_labels"],
                                                 "documents": [d["code_raw"] for d in after["documents"]]})]
    events, was, now = [], {}, {}
    if before["status_labels"] != after["status_labels"]:
        events.append(_event("status-changed", "", before["status_labels"], after["status_labels"]))
    for name in MILESTONES:
        if before[name] == after[name]:
            continue
        if before[name] is None:
            events.append(_event("milestone-added", name, None, after[name]))
        else:  # a date corrected or taken away: not "added"
            was[name], now[name] = before[name], after[name]
    for name in _OTHER_HEADER:
        if before[name] != after[name]:
            was[name], now[name] = before[name], after[name]
    old_docs, new_docs = ({d["code_raw"]: d for d in state["documents"]} for state in (before, after))
    for code, doc in new_docs.items():
        if code not in old_docs:
            events.append(_event("document-listed", code, None, {name: doc[name] for name in _LISTED}))
        elif doc != old_docs[code]:
            differing = [name for name in doc if doc[name] != old_docs[code][name]]
            was.setdefault("documents", {})[code] = {name: old_docs[code][name] for name in differing}
            now.setdefault("documents", {})[code] = {name: doc[name] for name in differing}
    gone = [code for code in old_docs if code not in new_docs]
    if gone:
        was["documents no longer listed"], now["documents no longer listed"] = [{"code_raw": c, "type_label": old_docs[c]["type_label"]} for c in gone], []
    unmatched = list(before["stage_events"])  # compared as lines, not by position: a line inserted in the middle is one new line
    for line in after["stage_events"]:
        if line in unmatched:
            unmatched.remove(line)
        else:
            events.append(_event("calendar-added", f"{line['stage_no']}. {line['stage_label']}", None, line))
    if unmatched:
        was["calendar lines no longer printed"], now["calendar lines no longer printed"] = unmatched, []
    if was or now:
        events.append(_event("other", ", ".join(sorted(set(was) | set(now))), was, now))
    return events


def version_events(before: dict, after: dict) -> list[dict]:
    events = [_event("version-found", key, None, found) for key, found in after.items() if key not in before]
    events += [_event("version-changed", key, before[key], after.get(key)) for key in before if before[key] != after.get(key)]
    return events


def written_as_parsed(documents_parsed: int, lines_parsed: int, after: dict) -> str:
    """"" when the rows stored by a write are as many as the parser read on the page; otherwise what does not add up."""
    stored_documents, stored_lines = len(after["documents"]), len(after["stage_events"])
    if (stored_documents, stored_lines) == (documents_parsed, lines_parsed):
        return ""
    return (f"{documents_parsed} document(s) and {lines_parsed} calendar line(s) were read on the page, "
            f"{stored_documents} and {stored_lines} are stored")


# ---------------------------------------------------------------- review items for a failed step

PAGE_ITEMS = ("refresh-page", "refresh-fetch")
TEXT_ITEM = "refresh-text"
SUMMARY_ITEM = "refresh-summary"


def raise_refresh_item(run: RefreshRun, dossier: Dossier | None, kind: str, key: str, message: str) -> None:
    """Open, or bring up to date, the review item of a failed step. One item per (dossier, kind, key); a number that
    is not stored has no dossier. An item an editor resolved or dismissed keeps that status."""
    now = timezone.now()
    with transaction.atomic():
        item = ReviewItem.objects.select_for_update().filter(dossier=dossier, kind=kind, key=key).first()
        if item is None:
            ReviewItem.objects.create(dossier=dossier, kind=kind, key=key, message=message, detail={"refresh_run": run.pk},
                                      first_seen=now, last_seen=now)
            return
        item.message, item.detail, item.last_seen = message, {"refresh_run": run.pk}, now
        if item.status == "gone":
            item.status = "open"
        item.save(update_fields=["message", "detail", "last_seen", "status"])


def settle_refresh_items(dossier: Dossier | None, kinds: tuple, key: str) -> None:
    """The step succeeded: its open items are marked as gone, also the one opened while the number had no dossier."""
    ReviewItem.objects.filter(Q(dossier=dossier) | Q(dossier__isnull=True), kind__in=kinds, key=key, status="open").update(status="gone")


# ---------------------------------------------------------------- the run

NUMBER_OUTCOMES = ("new", "missing", "curated", "unreadable", "failed")
PAGE_OUTCOMES = ("unchanged", "same-records", "changed", "curated", "unreadable", "failed")
COMPARED = ("unchanged", "same-records", "changed")  # outcomes of a page that was read and compared


class _Stop(Exception):
    """Ends the fetching steps: the budget is used up, or (trouble=True) the site or the connection is in trouble."""

    def __init__(self, message: str, trouble: bool = False):
        super().__init__(message)
        self.trouble = trouble


class _Overtaken(Exception):
    """Another import wrote the dossier between the comparison and the write."""


class _Mismatch(Exception):
    """The rows stored by a write are not as many as the parser read; raised inside the transaction, which undoes it."""


def change_summariser() -> Callable | None:
    """The function of work item 19 that counts the changed paragraphs of one dossier, when that code is installed."""
    if importlib.util.find_spec("reader.changes") is None:
        return None
    from reader.changes import summarise

    return summarise


class _Refresh:
    def __init__(self, run: RefreshRun, *, stop_after_missing: int, gap_window: int, stop_after_failures: int, stop_after_unreadable: int,
                 policy: FetchPolicy, log: Callable[[dict], None]):
        self.run, self.legislature, self.policy, self.log = run, run.legislature, policy, log
        self.stop_after_missing, self.gap_window = stop_after_missing, gap_window
        self.stop_after_failures, self.stop_after_unreadable = stop_after_failures, stop_after_unreadable
        self.counts = {"candidates": {}, "numbers": dict.fromkeys(NUMBER_OUTCOMES, 0), "pages": dict.fromkeys(PAGE_OUTCOMES, 0),
                       "texts": {}, "events": {}, "summary": {}}
        self._written: Dossier | None = None
        self.failure_run = self.unreadable_run = 0
        self.trouble = ""

    # ---- bookkeeping

    def stored(self):
        return Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=self.legislature)

    def left(self) -> int:
        return self.run.max_requests - self.run.requests

    def out_of_budget(self) -> _Stop:
        return _Stop(f"the limit of {self.run.max_requests} requests for one run was reached; the next run goes on from here")

    def spend(self) -> None:
        if self.left() < 1:
            raise self.out_of_budget()
        self.run.requests += 1  # counted before it is made: a request that fails was still made

    def beat(self) -> None:
        self.run.alive_at, self.run.counts = timezone.now(), self.counts
        self.run.save(update_fields=["alive_at", "requests", "counts", "problems"])

    def note(self, step: str, code: str, outcome: str, message: str) -> None:
        self.log({"step": step, "code": code, "outcome": outcome, "message": message, "at": timezone.now().isoformat(timespec="seconds")})

    def problem(self, step: str, code: str, outcome: str, message: str, dossier: Dossier | None, kind: str, key: str) -> None:
        self.run.problems.append({"code": code, "step": step, "outcome": outcome, "message": message})
        raise_refresh_item(self.run, dossier, kind, key, message)

    def after_request(self, outcome: str) -> None:
        """Rows of failed requests and of unreadable pages, counted over requests as the bulk import does."""
        if outcome == "curated":
            return
        self.failure_run = self.failure_run + 1 if outcome == "failed" else 0
        self.unreadable_run = self.unreadable_run + 1 if outcome == "unreadable" else 0 if outcome != "failed" else self.unreadable_run
        if self.stop_after_failures and self.failure_run >= self.stop_after_failures:
            raise _Stop(f"{self.failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it", trouble=True)
        if self.stop_after_unreadable and self.unreadable_run >= self.stop_after_unreadable:
            raise _Stop(f"{self.unreadable_run} pages in a row could not be read: the site may be answering with something other than dossier "
                        "pages (maintenance, a block), or its layout changed; stopped", trouble=True)

    def record(self, dossier: Dossier, events: list[dict], snapshot: SourceSnapshot) -> None:
        """Store the events of one write. Call inside the transaction of that write."""
        from legislation.models import DocumentText

        now, rows = timezone.now(), []
        for event in events:
            shown = snapshot
            if event["kind"].startswith("version-") and event["after"]:  # a version is shown by the text it was found in
                text = DocumentText.objects.filter(document__dossier=dossier, document__code_raw=event["after"]["document"]).select_related("snapshot").first()
                shown = text.snapshot if text is not None else snapshot
            rows.append(ChangeEvent(dossier=dossier, run=self.run, snapshot=shown, detected_at=now, **event))
        ChangeEvent.objects.bulk_create(rows)
        for event in events:
            self.counts["events"][event["kind"]] = self.counts["events"].get(event["kind"], 0) + 1

    # ---- the steps

    def go(self) -> None:
        stored = list(self.stored().only("status_labels", "gazette_published_on"))
        final = sum(1 for d in stored if is_final(d.status_labels, d.gazette_published_on))
        self.counts["candidates"] = {"open": len(stored) - final, "final": final}
        self.owed_summaries()
        try:
            self.owed_texts()
            self.new_numbers()
            self.open_dossiers()
        except _Stop as stop:
            self.run.stopped = str(stop)
            self.trouble = str(stop) if stop.trouble else ""

    def owed_summaries(self) -> None:
        """Counts of changed paragraphs that earlier runs owe, made before anything is asked for. No request.

        A run counts each dossier right after writing it, so what is owed is little: the dossier a run was writing when
        it was interrupted, crashed or was killed (the runs of this legislature that did not complete since the last
        one that did), and a dossier whose count failed and still has its review item open."""
        unfinished = RefreshRun.objects.filter(legislature=self.legislature, completed=False).exclude(pk=self.run.pk)
        last_completed = RefreshRun.objects.filter(legislature=self.legislature, completed=True).first()  # newest first
        if last_completed is not None:
            unfinished = unfinished.filter(started_at__gt=last_completed.started_at)
        written = ChangeEvent.objects.filter(run__in=unfinished).values("dossier")
        failed = ReviewItem.objects.filter(kind=SUMMARY_ITEM, status="open").values("dossier")
        for pk in self.stored().filter(Q(pk__in=written) | Q(pk__in=failed)).order_by("pk").values_list("pk", flat=True):
            self.summary(pk)

    def owed_texts(self) -> None:
        """Version documents, and the main document of a dossier without an adopted text, of dossiers an earlier
        refresh wrote, whose file was never obtained and that hold no text: the limit was reached before them, or the
        request failed."""
        listed = ChangeEvent.objects.filter(dossier__in=self.stored()).values("dossier")
        obtained = SourceSnapshot.objects.filter(kind="pdf").values("url")
        owed = (Document.objects.filter(dossier__in=listed, body="K", text__isnull=True).exclude(pdf_url="").exclude(pdf_url__in=obtained)
                .values_list("dossier", flat=True).distinct())
        dossiers = list(self.stored().filter(pk__in=list(owed)))
        # A dossier whose text failed goes behind those never asked for, the one that failed longest ago first, as pages
        # do (see candidates): files that fail every night must not stand before a file that would answer.
        failed = dict(ReviewItem.objects.filter(kind=TEXT_ITEM, dossier__in=dossiers).exclude(status="gone")
                      .values("dossier").annotate(at=Max("last_seen")).values_list("dossier", "at"))
        try:
            for dossier in sorted(dossiers, key=lambda d: (d.pk in failed, failed[d.pk].timestamp() if d.pk in failed else 0.0, d.pk)):
                if not curated_reason(dossier.code, dossier):
                    self.texts(dossier, page_written=False)
        except _Stop as stop:
            if not stop.trouble:
                raise  # the limit of requests: the run ends here
            # A row of failed requests among the texts owed ends this step, not the run. Since a new bill's main
            # document is owed too (work item 19b), a handful of files that never answer would otherwise end every
            # later run before a new number or an open dossier is looked at. The row is counted from zero again: a site
            # that answers nothing fails as often in the next step, and that ends the run.
            row, self.failure_run = self.failure_run, 0
            self.note("texts", "", "left", f"{row} requests for texts that earlier runs owe failed in a row: the other texts owed are left "
                      "for the next run, and this run goes on with the numbers that are not stored")

    def new_numbers(self) -> None:
        have = {int(n) for n in self.stored().values_list("number", flat=True) if n.isdigit()}
        highest = max(have)
        for number in range(max(1, highest - self.gap_window), highest):
            if number not in have:
                self.number(number)
        missing_run, number = 0, highest
        while missing_run < self.stop_after_missing and number < 99999:
            number += 1
            outcome = self.number(number)
            # A number that exists shows the numbering goes on; a failed or unreadable answer says nothing about it.
            missing_run = missing_run + 1 if outcome == "missing" else missing_run if outcome in ("failed", "unreadable") else 0

    def number(self, number: int) -> str:
        code = f"{self.legislature}K{number}"
        outcome, message, written = self.page(number, None)
        self.counts["numbers"][outcome] += 1
        self.note("numbers", code, outcome, message)
        if outcome in ("unreadable", "failed"):
            self.problem("numbers", code, outcome, message, None, "refresh-fetch" if outcome == "failed" else "refresh-page", code)
        self.beat()
        self.after_request(outcome)
        if written is not None:
            self.texts(written, page_written=True)
        return outcome

    def candidates(self) -> list[Dossier]:
        """Stored dossiers that are not final and were not handled in this run, the one asked for longest ago first:
        by the last time its page was compared or, when that is later, the last time asking for it failed. One never
        asked for by a refresh comes before all others, by the day its stored copy was taken.

        A page that failed goes to the back like one that was compared. Were it first again the next night, a handful
        of pages that fail every night (withdrawn, or in a layout the parser refuses) would reach the "in a row" limits
        at the start of every run, and no other open dossier would be compared again."""

        def asked(d: Dossier):
            return max((at for at in (d.page_checked_at, d.page_failed_at) if at is not None), default=None)

        def order(d: Dossier):
            taken = d.latest_snapshot.retrieved_at if d.latest_snapshot is not None else self.run.started_at
            return (asked(d) is not None, asked(d) or taken, int(d.number))

        dossiers = [d for d in self.stored().select_related("latest_snapshot", "last_run")
                    if not is_final(d.status_labels, d.gazette_published_on) and d.number.isdigit()
                    and not (asked(d) is not None and asked(d) >= self.run.started_at)]
        return sorted(dossiers, key=order)

    def open_dossiers(self) -> None:
        for dossier in self.candidates():
            outcome, message, written = self.page(int(dossier.number), dossier)
            self.counts["pages"][outcome] += 1
            self.note("pages", dossier.code, outcome, message)
            if outcome in ("unreadable", "failed"):
                Dossier.objects.filter(pk=dossier.pk).update(page_failed_at=timezone.now())  # its place in the next runs' queue
                self.problem("pages", dossier.code, outcome, message, dossier, "refresh-fetch" if outcome == "failed" else "refresh-page", dossier.code)
            self.beat()
            self.after_request(outcome)
            if written is not None:
                self.texts(written, page_written=True)

    def page(self, number: int, dossier: Dossier | None) -> tuple[str, str, Dossier | None]:
        """Compare one dossier page with the site, and write it when it differs. (outcome, message, the dossier when
        records were written: outcome "new" or "changed"). Raises _Stop when the budget is used up."""
        self._written = None
        outcome, message = self._page(number, dossier)
        return outcome, message, self._written

    def _page(self, number: int, dossier: Dossier | None) -> tuple[str, str]:
        from legislation.stagefinder import rebuild_detected

        code = f"{self.legislature}K{number}"
        reason = curated_reason(code, dossier)
        if reason:
            return "curated", reason
        manifest = page_only_manifest(self.legislature, number)
        spec, result = manifest.sources[0], ImportResult(code=code)
        self.spend()
        try:
            snapshot, raw = acquire(spec, offline=False, policy=self.policy, result=result)
        except FetchError as exc:
            if exc.status == 404:
                return ("missing", "") if dossier is None else ("failed", f"{code}: a stored dossier's page now answers 404")
            return "failed", str(exc)
        except ImportErrorReport as exc:  # an empty answer
            return "unreadable", str(exc)
        except ArchiveError as exc:
            return "failed", f"{code}: {type(exc).__name__}: {exc}"
        if dossier is not None and snapshot.pk == dossier.latest_snapshot_id:
            Dossier.objects.filter(pk=dossier.pk).update(page_checked_at=timezone.now())
            settle_refresh_items(dossier, PAGE_ITEMS, code)
            return "unchanged", ""

        def lookup():
            return Dossier.objects.select_for_update().filter(jurisdiction="BE", chamber="K", legislature=self.legislature, number=str(number)).first()

        before: dict = {}

        def recheck() -> None:  # inside the write's transaction, with the dossier's row locked
            current = lookup()
            if (current is None) != (dossier is None) or (current is not None and current.latest_snapshot_id != dossier.latest_snapshot_id):
                raise _Overtaken
            again = curated_reason(code, current)
            if again:
                raise _Curated(again)
            if current is not None:
                rebuild_detected(current)  # versions as the current finder finds them, so that only the page makes a difference
                before["state"] = stored_state(current)

        try:
            rec = HANDLERS[PAGE_KIND].parse(raw, spec, snapshot, manifest)
            if dossier is not None and (dossier.last_run is None
                                        or (dossier.last_run.parser_versions or {}).get(PAGE_KIND) != HANDLERS[PAGE_KIND].parser_version):
                # The stored rows were made by an older parser: read the stored copy again first, as reparse_pages does
                # and without an event, so that what differs afterwards is what changed at the site.
                try:
                    outcome, _, message = _reparse_one(dossier, number, dry_run=False)
                except _DatabaseLost as exc:  # as below: the connection is gone, the run ends and says so
                    raise OperationalError(str(exc)) from exc
                if outcome == "curated":
                    return "curated", message
                if outcome not in ("changed", "unchanged"):
                    return "unreadable", (f"{code}: its page changed at the site, but the stored copy cannot be read again with the current "
                                          f"parser, so what changed cannot be told; nothing was written ({message})")
            if dossier is not None and not page_changes(self.stored().get(pk=dossier.pk), rec):
                # Other bytes, the same records (the site printed the page differently): the copy is kept as evidence,
                # and nothing is written, so no import run and no event exist for a change that is none.
                Dossier.objects.filter(pk=dossier.pk).update(page_checked_at=timezone.now())
                settle_refresh_items(dossier, PAGE_ITEMS, code)
                return "same-records", f"{code}: the page differs from the stored copy in bytes and not in any record; copy {snapshot.sha256[:12]} kept, nothing written"
            with transaction.atomic():
                write_parsed(manifest, [(spec, snapshot, rec)], result, origin="live", before_write=recheck)
                written = lookup()
                after = stored_state(written)
                mismatch = written_as_parsed(len(rec.documents), len(rec.events), after)
                if mismatch:
                    raise _Mismatch(mismatch)
                was = before.get("state")
                events = page_events({k: v for k, v in was.items() if k != "versions"} if was else None, after)
                events += version_events(was["versions"] if was else {}, after["versions"])
                self.record(written, events, snapshot)
                # The start of the import run that read the page: a later comparison that finds it unchanged is later than this.
                Dossier.objects.filter(pk=written.pk).update(page_checked_at=written.last_run.started_at)
        except _Curated as exc:
            return "curated", str(exc)
        except _Overtaken:
            return "failed", f"{code}: another import wrote this dossier after its page was compared; nothing was written, the next run compares again"
        except _Mismatch as exc:
            return "unreadable", f"{code}: the counts do not add up, so the write was undone: {exc} (snapshot {snapshot.sha256[:12]} kept as evidence)"
        except ImportErrorReport as exc:
            return "unreadable", str(exc)  # the page is saved as evidence; the parser could not read it
        except (OperationalError, InterfaceError):
            raise  # the connection is gone: the next dossier would fail the same way, so the run ends and says so
        except DatabaseError as exc:
            return "unreadable", f"{code}: the database refused this dossier's records ({type(exc).__name__}: {exc}); nothing was written for it"
        except ArchiveError as exc:
            return "failed", f"{code}: {type(exc).__name__}: {exc}"
        except Exception as exc:
            # Not one of the failures above, so a fault in the code that reads or writes one dossier (the parser's
            # apply step, the version finder, the comparison of the rows). It stops this dossier, is reported like a
            # page that cannot be read and counts towards that limit; the run goes on with the next dossier.
            return "unreadable", (f"{code}: stopped by an unexpected error ({type(exc).__name__}: {exc}); the page that was fetched was "
                                  f"not written (snapshot {snapshot.sha256[:12]} kept as evidence)")
        settle_refresh_items(written, PAGE_ITEMS, code)
        self._written = written
        return ("new" if dossier is None else "changed"), "; ".join(result.messages)

    def texts(self, dossier: Dossier, *, page_written: bool) -> None:
        """The documents that print a version of the dossier's text, through the bulk text step (which asks the site
        only for a text it does not hold), and then its amendment sheets, through the bulk amendment step (which also
        reads the amendments); for a dossier whose page was not written in this run, only the texts an earlier run
        owes. A dossier that lists no adopted text has no versions to compare; its main document is read all the
        same when it holds no text, so that a bill that has just appeared can be read and found by the search.
        Then the count of the dossier's changed paragraphs, when its page or one of its texts was
        written: at once, also when the limit of requests ends the step halfway, so that a run that is interrupted
        later leaves the dossier counted."""
        from legislation.bulkamendments import sheet_documents
        from legislation.bulktexts import _archived_pdf, main_documents, version_documents

        wrote = page_written
        try:
            listed = Dossier.objects.prefetch_related("documents").get(pk=dossier.pk)
            versions = version_documents(listed)
            pending = [] if versions else [doc for doc in main_documents(listed) if not hasattr(doc, "text")]
            # The amendment sheets come after the versions of the text: when the limit ends the step, the versions are in.
            for doc in versions + pending + sheet_documents(listed):
                if page_written and doc in pending:
                    # A main document whose file is in the archive and holds no text was refused by the reader: reading
                    # it again gives the same and would report a failed step each time the page changes. It keeps its
                    # review item; `import_texts` reads it again after the reader changed. An archived answer that is
                    # not the file (a maintenance page) is asked for again.
                    kept = SourceSnapshot.objects.filter(kind="pdf", url=doc.pdf_url).order_by("-retrieved_at", "-id").first() if doc.pdf_url else None
                    due = kept is None or not _archived_pdf(kept.sha256)
                else:
                    due = page_written or (doc.pdf_url and not hasattr(doc, "text") and not SourceSnapshot.objects.filter(kind="pdf", url=doc.pdf_url).exists())
                if due:
                    wrote = self.text(doc) or wrote
        except _Stop:
            if wrote:
                self.summary(dossier.pk)
            raise
        if wrote:
            self.summary(dossier.pk)

    @contextmanager
    def text_events(self, dossier: Dossier, doc: Document, snapshot: SourceSnapshot):
        """Around the storing of one text, inside its transaction: the text and the versions before and after."""
        from legislation.models import DocumentText
        from legislation.stagefinder import rebuild_detected

        held = DocumentText.objects.filter(document=doc).select_related("snapshot").first()
        was = {"copy": held.snapshot.sha256, "pages": held.page_count} if held is not None else None
        if was is not None and was["copy"] == snapshot.sha256:
            yield  # the same copy read again by a newer extractor: a change of software, so no event, also not for versions
            return
        rebuild_detected(dossier)  # as in page(): the finder's own changes must not show up as events
        before = versions_state(dossier)
        yield
        pages = DocumentText.objects.filter(document=doc).values_list("page_count", flat=True).first()
        events = [_event("text-stored", doc.code_raw, was, {"copy": snapshot.sha256, "pages": pages})]
        self.record(dossier, events + version_events(before, versions_state(dossier)), snapshot)

    def text(self, doc: Document) -> bool:
        """Read one document; True when its text was stored. Raises _Stop when the limit of requests is reached."""
        from legislation.bulkamendments import is_current, read_sheet_document
        from legislation.bulktexts import PROBLEMS, read_document
        from legislation.bulktexts import _DatabaseLost as TextDatabaseLost
        from legislation.handlers import is_amendment_sheet

        allowed = self.left() >= 1
        try:
            if not is_amendment_sheet(doc):
                outcome, message, requested = read_document(doc, self.policy, allow_request=allowed, around_store=self.text_events)
            elif is_current(doc):
                outcome, message, requested = "fresh", "", False
            else:  # an amendment sheet: its text is stored as any text is, and its amendments are read from it
                outcome, message, requested, _ = read_sheet_document(doc, self.policy, allow_request=allowed, around_store=self.text_events)
        except (TextDatabaseLost, OperationalError, InterfaceError):
            raise  # the connection is gone: the next document would fail the same way, so the run ends and says so
        except Exception as exc:
            # A fault in the code that reads one document: it stops this document and is reported; the run goes on.
            # Whether the site was asked before it happened is not known here, so a request is counted.
            outcome, message, requested = "unreadable", f"{doc.code_raw}: stopped by an unexpected error ({type(exc).__name__}: {exc}); its text was not stored", allowed
        if requested:
            self.run.requests += 1
        self.counts["texts"][outcome] = self.counts["texts"].get(outcome, 0) + 1
        self.note("texts", doc.code_raw, outcome, message)
        if outcome in PROBLEMS:
            self.problem("texts", doc.code_raw, outcome, message, doc.dossier, TEXT_ITEM, doc.code_raw)
        elif outcome == "stored":
            settle_refresh_items(doc.dossier, (TEXT_ITEM,), doc.code_raw)
        self.beat()
        if outcome == "no-budget":
            raise self.out_of_budget()
        if requested and self.stop_after_failures:
            self.failure_run = self.failure_run + 1 if outcome == "failed" else 0
            if self.failure_run >= self.stop_after_failures:
                raise _Stop(f"{self.failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it", trouble=True)
        return outcome == "stored"

    def summary(self, pk: int) -> None:
        """Count the changed paragraphs (work item 19) of one dossier, in a transaction of its own. No request."""
        summarise, counted = change_summariser(), self.counts["summary"]
        if summarise is None:
            counted["not installed"] = counted.get("not installed", 0) + 1
            return
        counted.setdefault("dossiers", 0)
        try:
            with transaction.atomic():
                # The lock puts this count and a step that stores the dossier's versions again one after the other.
                locked = Dossier.objects.select_for_update().filter(pk=pk).first()
                if locked is None or curated_reason(locked.code, locked):
                    return
                summarise(locked)
        except (OperationalError, InterfaceError):
            raise
        except Exception as exc:  # the counting is another step's code: a dossier it cannot count must not undo the run
            dossier = Dossier.objects.get(pk=pk)
            message = f"{dossier.code}: the change summary failed with {type(exc).__name__}: {exc}"
            self.note("summary", dossier.code, "failed", message)
            self.problem("summary", dossier.code, "failed", message, dossier, SUMMARY_ITEM, dossier.code)
            return
        settle_refresh_items(locked, (SUMMARY_ITEM,), locked.code)
        counted["dossiers"] += 1


def _close(run: RefreshRun, work: _Refresh, crash: str = "") -> None:
    failed = len(run.problems)
    parts = [f"the run ended on an error: {crash}"] if crash else []
    parts += [work.trouble] if work.trouble else []
    parts += [f"{failed} step(s) failed; each is listed with this run and as a review item"] if failed else []
    run.counts, run.error, run.ended_at = work.counts, "; ".join(parts), timezone.now()
    run.alive_at, run.completed = run.ended_at, not crash
    run.save()


def run_refresh(legislature: int, *, max_requests: int, stop_after_missing: int = 20, gap_window: int = 200, stop_after_failures: int = 5,
                stop_after_unreadable: int = 10, policy: FetchPolicy | None = None, log: Callable[[dict], None] = lambda entry: None) -> RefreshRun:
    """One refresh of a legislature; returns its closed run row. ValueError for arguments that cannot be used or a
    legislature without stored dossiers; RefreshLocked when another run is open. Any other error closes the row with
    that error and is raised again."""
    if not 1 <= legislature <= 999:
        raise ValueError("legislature must be 1-999")
    if max_requests < 1 or stop_after_missing < 1 or min(gap_window, stop_after_failures, stop_after_unreadable) < 0:
        raise ValueError("max_requests and stop_after_missing must be at least 1; gap_window and the two other stop limits must not be negative")
    if not Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature).exists():
        raise ValueError(f"no dossier of legislature {legislature} is stored: read its pages first with import_legislature {legislature}")
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    run = open_run(legislature, max_requests)
    work = _Refresh(run, stop_after_missing=stop_after_missing, gap_window=gap_window, stop_after_failures=stop_after_failures,
                    stop_after_unreadable=stop_after_unreadable, policy=policy, log=log)
    try:
        work.go()
    except BaseException as exc:  # recorded on the run row, then raised again: nothing is swallowed
        try:
            _close(run, work, crash="interrupted before it finished (stopped by an operator or by the system)" if isinstance(exc, KeyboardInterrupt) else f"{type(exc).__name__}: {exc}")
        except DatabaseError:
            pass  # the database is what failed: the row stays open, and the next run reports it as a lock with its age
        raise
    _close(run, work)
    return run
