"""Bring in the dossier pages of a whole legislature, one after another, at the pace the official site asks for.

Only the dossier page is read (title, dates, documents, authors, procedure calendar). Which blocks form a text version
and which vote belongs to which amendment need an editor, so a dossier that has a case file, or was ever imported
from one, is never touched here: a page-only import would remove what the editor's file established. Texts stored by
the bulk text step (legislation.bulktexts) are kept by a page import and do not make a dossier an editor's.

After the page parser changes, `reparse_legislature` reads the stored copies again without a request and writes the
dossiers whose records differ, through the same code as a page import.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from django.conf import settings
from django.db import Error as DatabaseError
from django.db import InterfaceError, OperationalError
from django.utils import timezone

from .archive import ArchiveError, load
from .fetch import FetchError, FetchPolicy
from .importer import HANDLERS, ImportErrorReport, ImportResult, import_case, write_parsed
from .manifest import CaseManifest, SourceSpec
from .models import Dossier, ImportRun

PAGE_URL = "https://www.dekamer.be/flwb/html/{legislature}/N/{legislature}K{number:04d}.html"
OUTCOMES = ("imported", "fresh", "curated", "missing", "unreadable", "failed")
PAGE_KIND = "dossier-fiche"


class _Curated(Exception):
    """Raised inside the import transaction when an editor's import of the same dossier arrived meanwhile."""


class _DatabaseLost(Exception):
    pass


def page_only_manifest(legislature: int, number: int) -> CaseManifest:
    url = PAGE_URL.format(legislature=legislature, number=number)
    return CaseManifest(path=Path("(bulk import)"), jurisdiction="BE", chamber="K", legislature=legislature, number=str(number),
                        sources=(SourceSpec(kind=PAGE_KIND, url=url, language="nl"),), bulk=True)


def has_case_file(code: str) -> bool:
    return (Path(settings.BASE_DIR) / "manifests" / f"{code}.toml").is_file()


def holds_editor_records(dossier: Dossier) -> bool:
    """True when the dossier holds, or was ever built from, a case file: text versions, votes, speeches, or an import
    run that read any other kind of source than the page (a case file may live outside manifests/). A text alone does
    not count, nor does a version found by software: the bulk text step stores both without an import run and without an editor."""
    if dossier.text_stages.filter(origin="editor").exists() or dossier.decisions.exists() or dossier.interventions.exists():
        return True
    runs = ImportRun.objects.filter(case_code=dossier.code).values_list("parser_versions", flat=True)
    return any(set(versions or {}) - {PAGE_KIND} for versions in runs)


def curated_reason(code: str, dossier: Dossier | None) -> str:
    if has_case_file(code):
        return "has a case file in manifests/; import it with import_case"
    if dossier is not None and holds_editor_records(dossier):
        return "holds or once held records from a case file; not touched"
    return ""


@dataclass
class BulkReport:
    counts: dict = field(default_factory=lambda: dict.fromkeys(OUTCOMES, 0))
    problems: list = field(default_factory=list)  # (code, outcome, message)
    stopped: str = ""
    last_number: int = 0


def import_legislature(legislature: int, first: int, last: int, *, refresh_days: int, stop_after_missing: int, stop_after_failures: int,
                       stop_after_unreadable: int = 10, policy: FetchPolicy | None = None,
                       log: Callable[[dict], None] = lambda entry: None) -> BulkReport:
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 99999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 99999")
    if min(refresh_days, stop_after_missing, stop_after_failures, stop_after_unreadable) < 0 or refresh_days > 36500:
        raise ValueError("refresh_days must be 0-36500 and the three stop limits must not be negative")
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    report = BulkReport()
    missing_run = failure_run = unreadable_run = 0
    for number in range(first, last + 1):
        code = f"{legislature}K{number}"
        try:
            outcome, message = _one(legislature, number, code, refresh_days, policy)
        except KeyboardInterrupt:
            report.stopped = f"interrupted by the user at {code}; run again to continue"
            break
        except _DatabaseLost as exc:
            report.stopped = f"the database could not be reached at {code} ({exc}); run again to continue"
            break
        report.last_number = number
        report.counts[outcome] += 1
        if outcome in ("unreadable", "failed"):
            report.problems.append((code, outcome, message))
        log({"code": code, "outcome": outcome, "message": message, "at": timezone.now().isoformat(timespec="seconds")})
        # Missing numbers are counted in a row of numbers: a dossier that exists (read now, or stored and skipped) shows
        # the numbering goes on; a failed or unreadable answer says nothing about it and leaves the count alone.
        # Failures and unreadable pages are counted in a row of requests: skipped dossiers make none and change nothing.
        answered = outcome in ("imported", "missing", "unreadable", "failed")
        missing_run = missing_run + 1 if outcome == "missing" else missing_run if outcome in ("failed", "unreadable") else 0
        failure_run = failure_run + 1 if outcome == "failed" else 0 if answered else failure_run
        unreadable_run = unreadable_run + 1 if outcome == "unreadable" else 0 if answered else unreadable_run
        if stop_after_missing and missing_run >= stop_after_missing:
            report.stopped = f"{missing_run} numbers in a row do not exist: taken as the end of the legislature's numbering"
            break
        if stop_after_failures and failure_run >= stop_after_failures:
            report.stopped = f"{failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it"
            break
        if stop_after_unreadable and unreadable_run >= stop_after_unreadable:
            report.stopped = (f"{unreadable_run} pages in a row could not be read: the site may be answering with something other than "
                              "dossier pages (maintenance, a block); stopped")
            break
    return report


def _one(legislature: int, number: int, code: str, refresh_days: int, policy: FetchPolicy) -> tuple[str, str]:
    def lookup() -> Dossier | None:
        return (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=str(number))
                .select_related("latest_snapshot").first())

    def recheck() -> None:  # inside the import's transaction: an editor's import may have landed during the pause and the request
        reason = curated_reason(code, lookup())
        if reason:
            raise _Curated(reason)

    dossier = None
    try:
        dossier = lookup()
        reason = curated_reason(code, dossier)
        if reason:
            return "curated", reason
        if refresh_days and dossier is not None:
            # A page whose content did not change keeps its first snapshot, so the date of the last live run is what
            # says when it was last read. The dossier's last run may be a re-parse of the stored copy, which read
            # nothing from the site: the runs are asked, not the dossier.
            # The scheduled refresh stores nothing for a page it finds unchanged but the time of the comparison.
            read_at = [s.retrieved_at for s in (dossier.latest_snapshot,) if s is not None]
            read_at += [dossier.page_checked_at] if dossier.page_checked_at else []
            read_at += ImportRun.objects.filter(case_code=code, origin="live").order_by("-started_at").values_list("started_at", flat=True)[:1]
            if read_at and max(read_at) >= timezone.now() - timedelta(days=refresh_days):
                return "fresh", f"read on {max(read_at):%Y-%m-%d}"
        result = import_case(page_only_manifest(legislature, number), offline=False, policy=policy, before_write=recheck)
    except _Curated as exc:
        return "curated", str(exc)
    except FetchError as exc:
        if exc.status == 404 and dossier is not None:  # not the end of the numbering: something changed at the site
            return "failed", f"{code}: a stored dossier's page now answers 404"
        return ("missing", "") if exc.status == 404 else ("failed", str(exc))
    except ImportErrorReport as exc:
        return "unreadable", str(exc)  # the page was saved as evidence; the parser could not read it
    except (OperationalError, InterfaceError) as exc:
        raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc  # the connection is gone; the next number would fail the same way
    except DatabaseError as exc:
        return "unreadable", f"{code}: the database refused this dossier's records ({type(exc).__name__}: {exc}); nothing was written for it"
    except ArchiveError as exc:
        return "failed", f"{code}: {type(exc).__name__}: {exc}"
    return "imported", "; ".join(result.messages)


# ---------------------------------------------------------------- stored pages read again

REPARSE_OUTCOMES = ("changed", "unchanged", "curated", "unreadable", "failed")
HEADER_FIELDS = ("title", "submitted_on", "chamber_vote_on", "senate_vote_on", "law_dated_on", "gazette_published_on",
                 "gazette_number", "status_labels", "extra")
_DOCUMENT_FIELDS = ("code_raw", "body", "number", "is_main", "type_label", "filed_on", "distributed_on", "size_kb", "pdf_url", "notes", "extra")
_AUTHOR_FIELDS = ("printed", "name_raw", "party_raw", "role_raw", "member_key")
_EVENT_FIELDS = ("stage_no", "stage_label", "organ", "on", "label")


class _Overtaken(Exception):
    """Raised inside the write's transaction when another import wrote the dossier after it was compared."""


@dataclass
class ReparseReport:
    counts: dict = field(default_factory=lambda: dict.fromkeys(REPARSE_OUTCOMES, 0))
    fields: dict = field(default_factory=dict)  # field name -> number of dossiers that changed in it
    problems: list = field(default_factory=list)  # (code, outcome, message)
    stopped: str = ""


def _plain(record, names) -> dict:
    return {name: value.isoformat() if isinstance(value, date) else value
            for name, value in ((name, getattr(record, name)) for name in names)}


def _page_state(header, documents, authors_of, events) -> dict:
    """What a dossier page yields, in one comparable and JSON-ready shape, for stored rows and for parsed records alike."""
    state = _plain(header, HEADER_FIELDS)
    state["documents"] = sorted((_plain(d, _DOCUMENT_FIELDS) | {"authors": [_plain(a, _AUTHOR_FIELDS) for a in authors_of(d)]}
                                 for d in documents), key=lambda d: d["code_raw"])
    state["stage_events"] = [_plain(e, _EVENT_FIELDS) for e in events]
    return state


def page_changes(dossier: Dossier, rec) -> dict:
    """{field: {"before": stored, "after": parsed}} for every field in which the stored records differ from `rec`."""
    stored = _page_state(dossier, dossier.documents.all(), lambda d: d.authors.all(), dossier.stage_events.all())
    parsed = _page_state(rec, rec.documents, lambda d: d.authors, rec.events)
    return {name: {"before": stored[name], "after": parsed[name]} for name in stored if stored[name] != parsed[name]}


def reparse_legislature(legislature: int, first: int = 1, last: int = 99999, *, dry_run: bool = False,
                        log: Callable[[dict], None] = lambda entry: None) -> ReparseReport:
    """Read the stored copy of each dossier page of a legislature again with the current parser. No request is made.
    A dossier is written only when its records differ, in its own transaction and like a page import; a dossier with a
    case file is left alone. Safe to run twice: the second run finds nothing to change."""
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 99999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 99999")
    report = ReparseReport()
    dossiers = (Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature)
                .select_related("latest_snapshot").prefetch_related("documents__authors", "stage_events"))
    for number, dossier in sorted(((int(d.number), d) for d in dossiers), key=lambda pair: pair[0]):
        if not first <= number <= last:
            continue
        try:
            outcome, changes, message = _reparse_one(dossier, number, dry_run)
        except KeyboardInterrupt:
            report.stopped = f"interrupted by the user at {dossier.code}; run again to continue"
            break
        except _DatabaseLost as exc:
            report.stopped = f"the database could not be reached at {dossier.code} ({exc}); run again to continue"
            break
        report.counts[outcome] += 1
        for name in changes:
            report.fields[name] = report.fields.get(name, 0) + 1
        if outcome in ("unreadable", "failed"):
            report.problems.append((dossier.code, outcome, message))
        log({"code": dossier.code, "outcome": outcome, "changes": changes, "message": message, "written": bool(changes) and not dry_run,
             "at": timezone.now().isoformat(timespec="seconds")})
    return report


def _reparse_one(dossier: Dossier, number: int, dry_run: bool) -> tuple[str, dict, str]:
    code = dossier.code
    manifest = page_only_manifest(dossier.legislature, number)
    spec, snapshot = manifest.sources[0], dossier.latest_snapshot

    def recheck() -> None:  # inside the write's transaction, with the dossier's row locked
        current = Dossier.objects.select_for_update().filter(pk=dossier.pk).first()
        if current is None or (current.latest_snapshot_id, current.last_run_id) != (dossier.latest_snapshot_id, dossier.last_run_id):
            raise _Overtaken
        reason = curated_reason(code, current)
        if reason:
            raise _Curated(reason)

    try:
        reason = curated_reason(code, dossier)
        if reason:
            return "curated", {}, reason
        if snapshot is None or snapshot.kind != PAGE_KIND or snapshot.url != spec.url:
            return "failed", {}, f"{code}: no stored copy of its dossier page {spec.url}"
        rec = HANDLERS[PAGE_KIND].parse(load(snapshot.sha256), spec, snapshot, manifest)
        changes = page_changes(dossier, rec)
        if changes and not dry_run:
            write_parsed(manifest, [(spec, snapshot, rec)], ImportResult(code=code), origin="reparse", before_write=recheck)
    except _Curated as exc:
        return "curated", {}, str(exc)
    except _Overtaken:
        return "failed", {}, f"{code}: another import wrote this dossier after it was compared; nothing was written, run again"
    except ImportErrorReport as exc:
        return "unreadable", {}, str(exc)  # the current parser refuses the stored page; the dossier keeps its records
    except ArchiveError as exc:
        return "failed", {}, f"{code}: {exc}"
    except (OperationalError, InterfaceError) as exc:
        raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc
    except DatabaseError as exc:
        return "failed", {}, f"{code}: the database refused this dossier's records ({type(exc).__name__}: {exc}); nothing was written for it"
    return ("changed" if changes else "unchanged"), changes, ""


def jsonl_logger(path: Path) -> Callable[[dict], None]:
    path.parent.mkdir(parents=True, exist_ok=True)

    def write(entry: dict) -> None:
        with path.open("a", encoding="utf-8") as handle:  # appended line by line: a stopped run keeps what it did
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return write
