"""Run the cross-checks over what is stored and keep what each method answered.

Every check asks one question of one dossier or document in two or more ways written apart (see the module of each
way for what the ways share) and stores the answers side by side with a verdict:

* agree: every method that answered gives the same answer;
* tolerance: they differ by no more than the tolerance stated for the check (never counted as agreement);
* disagree: they differ by more: a person has to look;
* conflict ("the sources differ"): the methods agree on what each source prints, and the Chamber's own documents print
  two different values; both are stored in detail["printed"] with their sources and places, and nothing is corrected;
* unanswered: the first way gave no answer, or no second way did, so nothing was compared; detail["reason_class"]
  names why, with a key from the check's REASONS.

The check of a dossier page against rules has one source and no second method. Its rows are not agreement of methods
and have verdicts of their own: holds (no rule that could be tested is broken) and broken.

Each check's units, verdict rules, tolerances and rules version are in crosscheck/rules/<check>.py; what they share
(the outcome and the rules it must keep) is in crosscheck.outcome. This module holds the loop and the totals.

Nothing here asks the official site for anything: the inputs are stored rows and the stored copies of the PDFs. A
unit (one dossier or document under one check) is computed in a transaction of its own and skipped when the row it
has was made from the same inputs by the same method and rules versions, so a run can be stopped and started again.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from types import ModuleType
from typing import Callable

from django.db import transaction
from django.utils import timezone

from sources.models import Dossier

from . import outcome
from .models import AGREE, BROKEN, CONFLICT, DISAGREE, HOLDS, TOLERANCE, UNANSWERED, CrossCheck
from .outcome import CouldNotRun, Outcome, OutcomeRefused, Unit, known_reason, method, unit_key  # noqa: F401 - the shared names, offered here too
from .rules import bounds as bounds_rules
from .rules import counts as counts_rules
from .rules import facts as facts_rules
from .rules import page as page_rules
from .rules import parts as parts_rules
from .rules import sheets as sheets_rules
from .rules import signatories as signatories_rules
from .rules import text as text_rules

# ---------------------------------------------------------------- running

CHECKS: dict[str, ModuleType] = {  # each check's rules module: units(), RULES, REASONS
    "version-bounds": bounds_rules,
    "pdf-text": text_rules,
    "document-facts": facts_rules,
    "page-rules": page_rules,
    "change-counts": counts_rules,
    "amendment-numbers": sheets_rules,
    "document-parts": parts_rules,
    "sheet-signatories": signatories_rules,
}


@dataclass
class Report:
    computed: Counter = field(default_factory=Counter)  # kind -> units computed in this run
    current: Counter = field(default_factory=Counter)  # kind -> units whose row was already made from the same inputs
    removed: Counter = field(default_factory=Counter)  # kind -> rows of units that no longer exist
    failed: list = field(default_factory=list)  # (kind, dossier code, key, message)
    seconds: dict = field(default_factory=dict)


VERDICTS = (AGREE, TOLERANCE, DISAGREE, CONFLICT, UNANSWERED, HOLDS, BROKEN)
METHOD_VERDICTS = (AGREE, TOLERANCE, DISAGREE, CONFLICT, UNANSWERED)
RULE_VERDICTS = (HOLDS, BROKEN, UNANSWERED)  # one source: never agreement of methods, and never "the sources differ"


def verdicts_of(kind: str) -> tuple:
    """The verdicts a row of the check can have."""
    return RULE_VERDICTS if kind in CrossCheck.ONE_SOURCE else METHOD_VERDICTS


def digest(kind: str, inputs: list) -> str:
    """The digest of a unit of a check: its own rules version (read when called), the check and the unit's inputs."""
    return outcome.digest(CHECKS[kind].RULES, kind, inputs)


def run(legislature: int, *, kinds: list[str] | None = None, dossier: Dossier | None = None,
        progress: Callable[[str, int], None] = lambda kind, done: None) -> Report:
    """Compute every unit of the named checks (all when None) that has no current row. With a dossier, only its units;
    rows of units that no longer exist are removed only by a run over the whole legislature."""
    import time

    report = Report()
    for kind in dict.fromkeys(kinds or CHECKS):  # a check named twice runs once
        started = time.monotonic()
        held = {(d, key): (pk, value) for pk, d, key, value in
                CrossCheck.objects.filter(kind=kind, dossier__legislature=legislature).values_list("pk", "dossier_id", "key", "input_digest")}
        seen = set()
        rules = CHECKS[kind]
        for done, unit in enumerate(rules.units(legislature, dossier), start=1):
            seen.add((unit.dossier.pk, unit.key))
            value = digest(kind, unit.inputs)
            if held.get((unit.dossier.pk, unit.key), (None, ""))[1] == value:
                report.current[kind] += 1
                continue
            try:
                made = known_reason(unit.compute(), rules.REASONS, kind, verdicts_of(kind))
            except CouldNotRun as exc:
                report.failed.append((kind, unit.dossier.code, unit.key, str(exc)))
                continue
            except OutcomeRefused as exc:  # a fault of the check's rules: nothing is stored, the unit is named
                report.failed.append((kind, unit.dossier.code, unit.key, f"the outcome was refused: {exc}"))
                continue
            except Exception as exc:  # noqa: BLE001 - not swallowed: listed with its kind, the command ends with an error
                # One document nobody foresaw must not keep every later unit and check from being computed, on this run
                # and on each run after it. Nothing is stored for the unit, so it is tried again and listed again.
                report.failed.append((kind, unit.dossier.code, unit.key, f"{type(exc).__name__}: {exc}"))
                continue
            with transaction.atomic():
                CrossCheck.objects.update_or_create(dossier=unit.dossier, kind=kind, key=unit.key, defaults=dict(
                    document=unit.document, methods=made.methods, verdict=made.verdict, summary=made.summary, measure=made.measure,
                    detail=made.detail, input_digest=value, computed_at=timezone.now()))
            report.computed[kind] += 1
            progress(kind, done)
        if dossier is None:
            gone = [pk for where, (pk, _) in held.items() if where not in seen]
            if gone:
                report.removed[kind] = CrossCheck.objects.filter(pk__in=gone).delete()[0]
        report.seconds[kind] = time.monotonic() - started
    return report


NO_CLASS = "stored before reason classes were kept: run cross_check again"
UNLISTED = "a reason class this check no longer lists: run cross_check again"


def reason_counts(rows, kinds: list[str], reasons: dict[str, dict]) -> dict[str, list[dict]]:
    """Per check: its rows not comparable counted per reason class, as [{key, words, count}] in the order of the
    check's REASONS, classes without rows left out. A row stored without a class, or with one its check no longer
    lists, is counted apart with words that say so, never under a class. `rows` is a query of CrossCheck or SittingCheck."""
    found: Counter = Counter()
    for kind, key in rows.filter(verdict=UNANSWERED).values_list("kind", "detail__reason_class"):
        found[(kind, key or "")] += 1
    out = {}
    for kind in kinds:
        listed = reasons.get(kind, {})
        keys = list(listed) + sorted(key for check, key in found if check == kind and key not in listed)
        out[kind] = [{"key": key, "words": listed.get(key) or (UNLISTED if key else NO_CLASS), "count": found[(kind, key)]} for key in keys if found[(kind, key)]]
    return out


def totals(legislature: int) -> list[dict]:
    """Per check: how many units have each verdict, from the stored rows, and the rows not comparable per reason class
    (`reasons`). The command and the page print this list. one_source marks the check that is rules on one source:
    its rows are counted under holds and broken, apart from the checks in which methods agree or disagree."""
    rows = CrossCheck.objects.filter(dossier__legislature=legislature)
    found = Counter(rows.values_list("kind", "verdict"))
    kinds = [kind for kind, _ in CrossCheck.KINDS]
    by_reason = reason_counts(rows, kinds, {kind: CHECKS[kind].REASONS for kind in kinds})
    out = []
    for kind, title in CrossCheck.KINDS:
        row = {"kind": kind, "title": title, "one_source": kind in CrossCheck.ONE_SOURCE, **{verdict: found[(kind, verdict)] for verdict in VERDICTS}}
        row["total"] = sum(row[verdict] for verdict in VERDICTS)
        row["reasons"] = by_reason[kind]
        # Rows that agree where no second method confirms the last paragraph: part of `agree`, and named beside it.
        row["on_one_mark"] = rows.filter(kind=kind, verdict=AGREE, detail__has_key="last_paragraph_rests_on").count() if kind == "version-bounds" else 0
        out.append(row)
    return out
