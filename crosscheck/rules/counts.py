"""The rules of the check "change-counts": how many paragraphs are unchanged, reworded, removed and added between the
first and the last version of a dossier?

The stored counts (legislation.diffing) against a second count from the stored lines on (crosscheck.counts): the same
definitions, no shared code, no tolerance. The paragraphs are compared too, not only their numbers: a text that one way
loses in both versions can leave all five counts as they are.
"""
from __future__ import annotations

from collections import Counter
from typing import Iterator

from legislation.models import ChangeSummary, TextBlock
from sources.models import Dossier

from .. import counts
from ..models import AGREE, DISAGREE
from ..outcome import TEXT_ROLES, Outcome, Unit, method, unanswered

RULES = "counts-rules-0.4"
REASONS = {
    "version-not-located": "a version can no longer be located in the stored blocks, so the second count was not made",
}
FIRST, SECOND = "comparison shown by the site", "second count from the stored lines"
COUNT_KEYS = ("unchanged", "reworded", "moved", "removed", "added")


def units(legislature: int, dossier: Dossier | None) -> Iterator[Unit]:
    rows = (ChangeSummary.objects.counted().filter(dossier__legislature=legislature, same_by_statement=False)
            .select_related("dossier", "from_stage__document", "to_stage__document").order_by("dossier_id", "language"))
    if dossier is not None:
        rows = rows.filter(dossier=dossier)
    for row in rows:
        yield Unit(row.dossier, None, row.language, [counts.PAIRER, counts.ALIKE, counts.ELSEWHERE, row.pk, row.computed_at.isoformat(), row.engine_version,
                                                     row.finder_version, row.summary_version, [getattr(row, k) for k in COUNT_KEYS]],
                   lambda row=row: verdict(row))


def _only_one(first: list[str], second: list[str]) -> int:
    """How many paragraphs only one of two lists holds, a paragraph counted as often as it stands there."""
    one, two = Counter(first), Counter(second)
    return max((one - two).total(), (two - one).total())


def _plain(text: str) -> str:
    """A paragraph of the first way without the raised numbers that call notes: it writes them behind a word joiner."""
    first, *rest = text.split("\u2060")
    return first + "".join(piece.lstrip("⁰¹²³⁴⁵⁶⁷⁸⁹") for piece in rest)


def _stored(stage, language: str) -> list[tuple]:
    """The blocks of a version as it was located, without notes and their calls by the check's own rules."""
    blocks = TextBlock.objects.filter(doc_text__document_id=stage.source().document_id, role__in=TEXT_ROLES).values_list("anchor", "page", "role", "language", "text")
    return counts.without_notes([(b.anchor, b.page, b.role, lines) for b, _, lines in stage.located(language)], list(blocks))


def verdict(row) -> Outcome:
    from legislation.diffing import normalise_paragraphs  # the first way's own answer to how the text is cut

    first = {key: getattr(row, key) for key in COUNT_KEYS}
    shares = "the two versions as located by the site, with the line ends of their stored blocks"
    methods = [method(FIRST, row.engine_version, first, shares=shares)]
    try:
        printed = [stage.printed(row.language) for stage in (row.from_stage, row.to_stage)]
        stored = [_stored(stage, row.language) for stage in (row.from_stage, row.to_stage)]
    except ValueError:
        methods.append(method(SECOND, counts.PAIRER, None, "a version can no longer be located in the stored blocks"))
        return unanswered(methods, "version-not-located", "A version can no longer be located in the stored blocks, so the second count was not made.")
    left, right = (counts.paragraphs(blocks) for blocks in stored)
    otherwise = sum(_only_one([counts.same(_plain(p[1])) for p in normalise_paragraphs(blocks)], [counts.same(text) for text in own]) for blocks, own in zip(printed, (left, right)))
    second = counts.count(left, right)
    methods.append(method(SECOND, counts.PAIRER, second, shares=shares))
    apart = {key: second[key] - first[key] for key in COUNT_KEYS if second[key] != first[key]}
    cut = (sum(first.values()) - first["added"], sum(first.values()) - first["removed"])
    detail = {"from": row.from_stage.key, "to": row.to_stage.key, "paragraphs_earlier": len(left), "paragraphs_later": len(right), "apart": apart, "paragraphs_cut_otherwise": otherwise}
    if not apart and not otherwise:
        return Outcome(methods, AGREE, "Both ways give the same paragraphs and the same five counts.", 0, detail)
    summary = "Both ways give the same five counts." if not apart else "The second count differs: " + ", ".join(f"{value:+d} {key}" for key, value in apart.items()) + f", of {len(left)} and {len(right)} paragraphs."
    if otherwise:
        summary += f" {otherwise} paragraph(s) are cut otherwise by one of the two ways."
    elif cut != (len(left), len(right)):
        summary += f" The site's counts add up to {cut[0]} and {cut[1]} paragraphs: the versions changed since the counts were stored."
    elif set(apart) <= {"moved", "removed", "added"}:
        summary += " Where several pairings in order are equally good, the two ways can take different ones, and other paragraphs are left over."
    return Outcome(methods, DISAGREE, summary, max([otherwise, *(abs(value) for value in apart.values())]), detail)
