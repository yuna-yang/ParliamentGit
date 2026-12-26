"""What every cross-check shares: the outcome of a unit and the rules it must keep, a method's answer, the stored copy
of a file, the key of a unit about a document, and the digest of a unit's inputs.

The checks themselves are in crosscheck/rules/ (one file each) and crosscheck/sittings.py; crosscheck/runner.py runs
them. An outcome is refused where it is made, so that no check can store a verdict its evidence does not carry:

* conflict ("the sources differ") needs detail["printed"]: at least two values, each from a different printed source,
  each with its place and with at least two readings that give it (the methods reading that source agree, or a
  second reading of it confirms the value), and not all the same value;
* unanswered needs detail["reason_class"], a fixed key, beside the plain sentence of its summary; the runner checks
  that the key is one its check lists;
* no other verdict carries a reason class.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Callable

from sources import archive
from sources.models import Document, Dossier

from .models import AGREE, BROKEN, CONFLICT, DISAGREE, HOLDS, TOLERANCE, UNANSWERED

VERDICTS = (AGREE, TOLERANCE, DISAGREE, CONFLICT, UNANSWERED, HOLDS, BROKEN)
REASON_KEY = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
SHARES_BLOCKS = "the stored blocks of the document (one PDF reader)"


class CouldNotRun(Exception):
    """A unit could not be computed for a reason that is the installation's, not the document's (a stored copy is missing)."""


class OutcomeRefused(ValueError):
    """A check made an outcome its evidence does not carry. A fault of the check: the unit fails and nothing is stored."""


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _refuse_printed(printed) -> str:
    """Why detail["printed"] cannot carry "the sources differ", or "" when it can."""
    if not isinstance(printed, list) or len(printed) < 2:
        return "it needs at least two printed values in detail['printed']"
    for entry in printed:
        if not isinstance(entry, dict) or entry.get("value") in (None, "", [], {}):
            return f"each printed value needs a value: {entry!r}"
        if not (_text(entry.get("source")) and _text(entry.get("place"))):
            return f"each printed value needs its source and its place: {entry!r}"
        readings = entry.get("read_by")
        if not isinstance(readings, list) or len({r for r in readings if _text(r)}) < 2 or not all(_text(r) for r in readings):
            return f"each printed value needs two readings of its source that give it (read_by): {entry!r}"
    sources = [entry["source"].strip() for entry in printed]
    if len(set(sources)) != len(sources):
        return f"each printed value must come from a different source, not {', '.join(sources)}"
    if len({json.dumps(entry["value"], sort_keys=True, default=str) for entry in printed}) < 2:
        return "the printed values are the same: the sources do not differ"
    return ""


@dataclass
class Outcome:
    methods: list
    verdict: str
    summary: str = ""
    measure: int = 0
    detail: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.verdict not in VERDICTS:
            raise OutcomeRefused(f"unknown verdict {self.verdict!r}")
        reason = self.detail.get("reason_class")
        if self.verdict == UNANSWERED:
            if not isinstance(reason, str) or not REASON_KEY.fullmatch(reason):
                raise OutcomeRefused(f"a row that is not comparable needs a reason class (a fixed key such as 'pointer'), not {reason!r}")
        elif "reason_class" in self.detail:
            raise OutcomeRefused(f"only a row that is not comparable has a reason class, not a row with the verdict {self.verdict!r}")
        if self.verdict == CONFLICT and (why := _refuse_printed(self.detail.get("printed"))):
            raise OutcomeRefused(f"the verdict 'the sources differ' is refused: {why}")


def unanswered(methods: list, reason_class: str, summary: str, detail: dict | None = None, measure: int = 0) -> Outcome:
    """A row that is not comparable, for the reason class named (a key of its check's REASONS)."""
    return Outcome(methods, UNANSWERED, summary, measure, {**(detail or {}), "reason_class": reason_class})


@dataclass
class Unit:
    dossier: Dossier
    document: Document | None
    key: str
    inputs: list  # everything the outcome depends on, for the digest
    compute: Callable[[], Outcome]


def method(name: str, version: str, answer=None, reason: str = "", shares: str = "") -> dict:
    return {"name": name, "version": version, "answer": answer, "reason": reason, "shares": shares}


def load_copy(digest: str, what: str) -> bytes:
    """The stored copy of a file. Called as outcome.load_copy, so that a test can replace it."""
    try:
        return archive.load(digest)
    except archive.ArchiveError as exc:
        raise CouldNotRun(f"the stored copy of {what} cannot be read: {exc}") from exc


def unit_key(doc: Document) -> str:
    """The key of a unit about one document. A dossier page can list several documents of the other house under one
    number (eleven Senate documents numbered 001 on one page of legislature 56): those are told apart by their full
    code, which is unique within a dossier; the house's own documents keep their number."""
    return doc.number if doc.body == doc.dossier.chamber else doc.code_raw


def dossiers(legislature: int, dossier: Dossier | None) -> list:
    """The dossiers of a legislature (or the one named), with their documents and texts, in the order of their numbers."""
    from django.db.models import Prefetch

    rows = Dossier.objects.filter(legislature=legislature) if dossier is None else Dossier.objects.filter(pk=dossier.pk)
    rows = rows.prefetch_related(Prefetch("documents", queryset=Document.objects.select_related("text__snapshot")))
    return sorted(rows, key=lambda d: (int(d.number) if d.number.isdigit() else 0, d.number))


def texts(legislature: int, dossier: Dossier | None):
    """The stored texts of the documents of a legislature (or of the dossier named)."""
    from legislation.models import DocumentText

    rows = DocumentText.objects.filter(document__dossier__legislature=legislature).select_related("document__dossier", "snapshot")
    if dossier is not None:
        rows = rows.filter(document__dossier=dossier)
    return rows.order_by("document__dossier_id", "document__body", "document__number")


def digest(rules: str, kind: str, inputs: list) -> str:
    """The digest of a unit: its check's own rules version, the check and the unit's inputs."""
    return hashlib.sha256(json.dumps([rules, kind, inputs], default=str, sort_keys=True).encode()).hexdigest()


def known_reason(outcome: Outcome, reasons: dict, kind: str) -> Outcome:
    """The outcome, once its reason class (if any) is one the check lists."""
    reason = outcome.detail.get("reason_class")
    if reason is not None and reason not in reasons:
        raise OutcomeRefused(f"the reason class {reason!r} is not one of this check's ({kind}: {', '.join(reasons) or 'none'})")
    return outcome
