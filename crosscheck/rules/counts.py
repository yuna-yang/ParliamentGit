"""The rules of the check "change-counts": how many paragraphs are unchanged, reworded, removed and added between the
first and the last version of a dossier?

The stored counts (legislation.diffing, pairing in reading order) against a pairing without order (crosscheck.counts).
"""
from __future__ import annotations

from typing import Iterator

from legislation.models import ChangeSummary
from sources.models import Dossier

from .. import counts
from ..models import AGREE, DISAGREE, TOLERANCE
from ..outcome import Outcome, Unit, method, unanswered

RULES = "counts-rules-0.1"
REASONS = {
    "version-not-located": "a version can no longer be located in the stored blocks, so the second count was not made",
}

# Paragraphs by which the unordered count may exceed the count in reading order: the larger of 2 and this share of
# the paragraphs of the two versions together.
COUNT_SHARE = 0.02
COUNT_KEYS = ("unchanged", "reworded", "removed", "added")


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    rows = (ChangeSummary.objects.counted().filter(dossier__legislature=legislature, same_by_statement=False)
            .select_related("dossier", "from_stage__document", "to_stage__document").order_by("dossier_id", "language"))
    if dossier is not None:
        rows = rows.filter(dossier=dossier)
    for row in rows:
        yield Unit(row.dossier, None, row.language, [counts.PAIRER, counts.ALIKE, COUNT_SHARE, row.pk, row.computed_at.isoformat(), row.engine_version,
                                                     row.finder_version, row.summary_version, [getattr(row, k) for k in COUNT_KEYS]],
                   lambda row=row: verdict(row))


def verdict(row) -> Outcome:
    from legislation.diffing import normalise_paragraphs

    first = {key: getattr(row, key) for key in COUNT_KEYS}
    shares = "the two versions as located and cut into paragraphs by the site"
    methods = [method("pairing in reading order", row.engine_version, first, shares=shares)]
    try:
        # With their stored lines, as the first count takes them: it divides a block at a heading printed inside it.
        left = [paragraph[1] for paragraph in normalise_paragraphs(row.from_stage.printed(row.language))]
        right = [paragraph[1] for paragraph in normalise_paragraphs(row.to_stage.printed(row.language))]
    except ValueError:
        methods.append(method("pairing without order", counts.PAIRER, None, "a version can no longer be located in the stored blocks"))
        return unanswered(methods, "version-not-located", "A version can no longer be located in the stored blocks, so the second count was not made.")
    second = counts.count_unordered(left, right)
    methods.append(method("pairing without order", counts.PAIRER, second, shares=shares))
    if first["unchanged"] + first["reworded"] + first["removed"] != len(left) or first["unchanged"] + first["reworded"] + first["added"] != len(right):
        return Outcome(methods, DISAGREE, f"The stored counts do not add up to the paragraphs of the two versions as they are stored now ({len(left)} and {len(right)}): "
                       "the versions changed since the count, or the count is wrong.", abs(len(left) - first["unchanged"] - first["reworded"] - first["removed"]) or 1)
    more_same = second["unchanged"] - first["unchanged"]
    more_paired = second["unchanged"] + second["reworded"] - first["unchanged"] - first["reworded"]
    measure = max(abs(more_same), abs(more_paired))
    detail = {"from": row.from_stage.key, "to": row.to_stage.key, "paragraphs_earlier": len(left), "paragraphs_later": len(right),
              "more_unchanged_without_order": more_same, "more_paired_without_order": more_paired}
    if all(first[key] == second[key] for key in COUNT_KEYS):
        return Outcome(methods, AGREE, "Both ways give the same four counts.", 0, detail)
    allowed = max(2, COUNT_SHARE * (len(left) + len(right)))
    summary = (f"Without regard to order {more_same:+d} paragraph(s) are unchanged and {more_paired:+d} are unchanged or reworded, of {len(left)} and {len(right)} "
               f"(tolerance: {allowed:g}). More without order means paragraphs that moved, or a pairing in reading order that slipped.")
    return Outcome(methods, TOLERANCE if measure <= allowed else DISAGREE, summary, measure, detail)
