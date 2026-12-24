"""Bring in the dossier pages of a whole legislature, one after another, at the pace the official site asks for.

Only the dossier page is read (title, dates, documents, authors, procedure calendar). Which blocks form a text version
and which vote belongs to which amendment need an editor, so a dossier that has a case file, or was ever imported
from one, is never touched here: a page-only import would remove what the editor's file established. Texts stored by
the bulk text step (legislation.bulktexts) are kept by a page import and do not make a dossier an editor's.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Callable

from django.conf import settings
from django.db import Error as DatabaseError
from django.db import InterfaceError, OperationalError
from django.utils import timezone

from .archive import ArchiveError
from .fetch import FetchError, FetchPolicy
from .importer import ImportErrorReport, import_case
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
                .select_related("latest_snapshot", "last_run").first())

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
            # says when it was last read.
            read_at = [s.retrieved_at for s in (dossier.latest_snapshot,) if s is not None]
            if dossier.last_run is not None and dossier.last_run.origin == "live":
                read_at.append(dossier.last_run.started_at)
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


def jsonl_logger(path: Path) -> Callable[[dict], None]:
    path.parent.mkdir(parents=True, exist_ok=True)

    def write(entry: dict) -> None:
        with path.open("a", encoding="utf-8") as handle:  # appended line by line: a stopped run keeps what it did
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return write
