"""The rules of the check "page-rules": does what was read from a dossier page hold together?

One source and no second method: the verdicts are HOLDS and BROKEN, never agreement (crosscheck.facts.page_rules,
whose method version is facts.RULES; this file's own version is RULES below).
"""
from __future__ import annotations

import json
from typing import Iterator

from legislation.bulktexts import is_adopted_text
from sources.models import Dossier

from .. import facts, outcome
from ..models import BROKEN, HOLDS
from ..outcome import Outcome, Unit, method, unanswered

RULES = "page-rules-0.1"
REASONS = {
    "no-values-printed": "the page prints none of the values the rules need, so no rule could be tested",
}


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    for d in outcome.dossiers(legislature, dossier):
        values = dict(submitted_on=d.submitted_on, status_labels=list(d.status_labels), law_dated_on=d.law_dated_on, gazette_published_on=d.gazette_published_on,
                      documents=[{"number": doc.number, "filed_on": doc.filed_on, "distributed_on": doc.distributed_on, "adopted_text": is_adopted_text(doc)}
                                 for doc in sorted(d.documents.all(), key=lambda doc: doc.number) if doc.body == d.chamber])
        yield Unit(d, None, "", [facts.RULES, json.dumps(values, default=str, sort_keys=True)], lambda values=values: verdict(values))


def verdict(values: dict) -> Outcome:
    """One source, no second method: the verdicts are HOLDS and BROKEN, never agreement. A rule the page prints no values
    for has no answer (it was not tested; the reason says which values are missing) and is not counted as holding."""
    results = facts.page_rules(**values)
    shares = "the dossier page (one source)"
    methods = [method(r["rule"], facts.RULES, None, r["detail"], shares=shares) if r["holds"] is None else
               method(r["rule"], facts.RULES, {"holds": r["holds"], "detail": r["detail"]}, shares=shares) for r in results]
    tested = [r for r in results if r["holds"] is not None]
    broken = [r for r in tested if not r["holds"]]
    untested = len(results) - len(tested)
    could = f"{len(tested)} of the {len(results)} rules could be tested" + (
        f"; {untested} could not, because the page prints no values for {'it' if untested == 1 else 'them'}" if untested else "")
    if broken:
        return Outcome(methods, BROKEN, " ".join(f"{r['rule']}: not so ({r['detail']})." for r in broken) + f" {could[0].upper()}{could[1:]}.", len(broken))
    if not tested:
        return unanswered(methods, "no-values-printed", f"None of the {len(results)} rules could be tested: the page prints no values for them.")
    return Outcome(methods, HOLDS, f"No rule is broken: {could}.")
