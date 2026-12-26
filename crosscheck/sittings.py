"""Run the cross-checks of the votes read in bulk: one unit per plenary sitting.

Two questions per sitting, each answered by the reader's stored rows and by a second reading of the stored file
(crosscheck.votes), with the verdicts of crosscheck.runner; a row that is not comparable names its reason class from
REASONS, and the rules of both checks have the version RULES, part of the digest of every row:

* vote-numbers: which votes does the report number? The stored votes, the distinct markers in the body, and the
  headings of the lists in the annex; and for each vote, how often the body marks it (and carries an earlier result
  over), whether the annex heads it and its form where either states one, and the numbers 1..n without a gap.
* vote-totals: for every vote that was read, the stored ballots counted per answer, the counts printed at the vote
  and the counts and number of names printed in the annex.

Nothing here asks the official site for anything. A sitting whose rows were made from the same file by the same
versions is not computed again. Sittings read for a case file are not checked here: an editor answers for those.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from typing import Callable

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from proceedings.models import Ballot, ListedSitting
from proceedings.report import DEFAULT_ENCODING

from . import outcome, votes
from .models import AGREE, CONFLICT, DISAGREE, UNANSWERED, SittingCheck
from .outcome import CouldNotRun, Outcome, OutcomeRefused, known_reason, method, unanswered
from .runner import Report, reason_counts

KINDS = tuple(kind for kind, _ in SittingCheck.KINDS)
RULES = "sittings-rules-0.1"
_REFUSED = "the vote reader refused the file of the report"
_UNREAD = "the second reading (as plain text) gives no text of the file"
REASONS = {
    "vote-numbers": {"reader-refused": _REFUSED, "second-reader-failed": _UNREAD},
    "vote-totals": {"reader-refused": _REFUSED, "second-reader-failed": _UNREAD,
                    "no-vote-read": "the report numbers votes and none of them was read (each is stored as not read, with its reason)",
                    "no-numbered-vote": "the vote reader stored no vote for this sitting, so there is nothing to compare (the check of the vote "
                                        "numbers says whether the report numbers any)"},
}
VERDICTS = (AGREE, DISAGREE, CONFLICT, UNANSWERED)  # no tolerance: the sitting checks state none
SHARES = "the stored file of the report, and nothing else"
FIRST = "vote reader"


def _units(legislature: int):
    """(listing, stored votes with their ballots counted per answer) for every sitting read in bulk."""
    listings = (ListedSitting.objects.filter(legislature=legislature, sitting__isnull=False).exclude(reader_version="")
                .select_related("sitting__snapshot").order_by("number"))
    cast: dict = defaultdict(Counter)
    for roll, choice in Ballot.objects.filter(roll_call__sitting__legislature=legislature, roll_call__origin="software").values_list("roll_call_id", "choice"):
        cast[roll][choice] += 1
    for listing in listings:
        rolls = [{"number": r.number, "form": r.form, "not_read": bool(r.not_read), "printed": [r.yes, r.no, r.abstain],
                  "ballots": [cast[r.pk]["yes"], cast[r.pk]["no"], cast[r.pk]["abstain"]],
                  "markers": r.marked, "carried": r.carried, "in_annex": r.annex_index is not None}
                 for r in listing.sitting.roll_calls.filter(origin="software").order_by("number").annotate(
                     marked=Count("questions"), carried=Count("questions", filter=Q(questions__carried_over=True)))]
        yield listing, rolls


def _outcomes(listing: ListedSitting, rolls: list[dict]) -> dict[str, Outcome]:
    sitting = listing.sitting
    refused = listing.refused
    first = {"version": listing.reader_version, "reason": f"the reader refused the file: {refused}" if refused else "", "shares": SHARES}
    raw = outcome.load_copy(sitting.snapshot.sha256, f"the report of sitting {sitting.number}")
    names = ("vote markers in the text of the file", "headings of the lists in the annex", "counts printed at the vote, second reading",
             "counts and names printed in the annex, second reading")
    try:
        found = votes.count(raw, sitting.snapshot.encoding or DEFAULT_ENCODING)
    except votes.SecondReadError as exc:
        none = [method(FIRST, **first)] + [method(name, votes.COUNTER, None, str(exc), SHARES) for name in names[:2]]
        return {kind: unanswered(none, "second-reader-failed", f"The second reading gives no text: {exc}") for kind in KINDS}
    out = {}
    # ---- which votes
    stored = [r["number"] for r in rolls]
    lists = [stored, sorted(found["markers"]), sorted(found["lists"])]
    keyed = lambda values: {str(n): v for n, v in sorted(values.items()) if v}  # noqa: E731 - JSON keys are text
    methods = [method(FIRST, answer=None if refused else {"count": len(stored), "numbers": stored, "in_body": keyed({r["number"]: r["markers"] for r in rolls}),
                                                          "carried": keyed({r["number"]: r["carried"] for r in rolls}),
                                                          "in_annex": [r["number"] for r in rolls if r["in_annex"]],
                                                          "forms": keyed({r["number"]: r["form"] for r in rolls})}, **first),
               method(names[0], votes.COUNTER, {"count": len(lists[1]), "numbers": lists[1], "in_body": keyed(found["occurrences"]), "carried": keyed(found["carried"]),
                                                "forms": keyed(found["body_forms"]), "annulled": found["annulled_in_body"],
                                                "unnumbered": found["unnumbered"]}, shares=SHARES),
               method(names[1], votes.COUNTER, {"count": len(lists[2]), "numbers": lists[2], "forms": keyed(found["annex_forms"]), "status": keyed(found["status"])},
                      shares=SHARES)]
    if refused:
        out["vote-numbers"] = unanswered(methods, "reader-refused", f"The reader refused the file; the second reading finds {len(lists[1])} marked vote(s) and "
                                         f"{len(lists[2])} list(s) in the annex.")
    else:
        by_vote, gaps, beyond, signs = _number_differences(rolls, found)
        if not (by_vote or gaps or beyond or signs) and lists[0] == lists[1] == lists[2]:
            out["vote-numbers"] = Outcome(methods, AGREE, f"Three counts give the same {len(stored)} vote number(s)"
                                          + (", each marked as often in the body, listed in the annex and of the same form." if stored else "."))
        else:
            words = []
            odd = sorted(n for n in set().union(*map(set, lists)) if not all(numbers.count(n) == 1 for numbers in lists))
            if odd:
                words.append(f"The counts are {len(lists[0])} (reader), {len(lists[1])} (markers in the body) and {len(lists[2])} (lists in the annex); "
                             f"numbers not found once by all three: {', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}.")
            if by_vote:
                shown = list(by_vote.items())[:12]
                words.append("Vote by vote: " + "; ".join(f"vote {n}: {', '.join(said)}" for n, said in shown) + (" …" if len(by_vote) > len(shown) else "") + ".")
            if gaps:
                top = max(n for n in set().union(*map(set, lists), found["annulled_in_body"]) if n <= votes.MOST)
                words.append(f"The numbers do not run from 1 to {top} without a gap: "
                             f"{', '.join(map(str, gaps[:30]))} missing from the series in every method.")
            if beyond:
                words.append(f"Vote number{'s' if len(beyond) > 1 else ''} {', '.join(map(str, beyond[:10]))}{' …' if len(beyond) > 10 else ''} "
                             f"{'are' if len(beyond) > 1 else 'is'} above {votes.MOST}, more votes than a sitting holds (a misprint or a number "
                             f"joined to a marker); the series is checked up to {votes.MOST} only.")
            if signs:
                words.append(f"The second reading finds {len(signs)} sign(s) of a vote that no marker numbers: "
                             + "; ".join(f"{sign['sign']} at line {sign['line']} of the plain text (“{sign['text'][:60]}”)" for sign in signs[:5])
                             + (" …" if len(signs) > 5 else "") + ".")
            out["vote-numbers"] = Outcome(methods, DISAGREE, " ".join(words), len(set(odd) | set(by_vote) | set(beyond)) + len(gaps) + len(signs))
    # ---- the counts of every vote that was read
    read = [r for r in rolls if not r["not_read"]]
    unread = len(rolls) - len(read)
    ballots = {str(r["number"]): r["ballots"] if r["form"] == "named" else r["printed"] for r in read}
    at_vote = {str(n): found["at_vote"].get(n) for n in (r["number"] for r in read)}
    in_annex = {str(n): found["in_annex"].get(n) for n in (r["number"] for r in read)}
    counted = {str(r["number"]): found["names"].get(r["number"]) if r["form"] == "named" else None for r in read}
    methods = [method("stored ballots, counted per answer" + (" (for an electronic count: the stored figure)" if any(r["form"] == "count" for r in read) else ""),
                      listing.reader_version, None if refused or not read else ballots, first["reason"], SHARES),
               method(names[2], votes.COUNTER, at_vote if read else None, shares=SHARES),
               method(names[3], votes.COUNTER, in_annex if read else None, shares=SHARES)]
    detail = {"votes_read": len(read), "votes_not_read": unread, "names_counted_in_annex": counted}
    if not read:
        why, reason = (("The reader refused the file.", "reader-refused") if refused else
                       (f"No vote of this sitting was read ({unread} stored as not read).", "no-vote-read") if unread else ("The sitting has no vote.", "no-numbered-vote"))
        out["vote-totals"] = unanswered(methods, reason, why, detail)
    else:
        odd = [r["number"] for r in read if not (ballots[str(r["number"])] == at_vote[str(r["number"])] == in_annex[str(r["number"])]
                                                 and (r["form"] != "named" or counted[str(r["number"])] == in_annex[str(r["number"])]))]
        if odd:
            out["vote-totals"] = Outcome(methods, DISAGREE, f"The figures differ for {len(odd)} of {len(read)} vote(s) read: vote "
                                         f"{', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}.", len(odd), detail)
        else:
            out["vote-totals"] = Outcome(methods, AGREE, f"For each of the {len(read)} vote(s) read, the stored ballots, the counts printed at the vote and the "
                                         "counts and names printed in the annex give the same figures." + (f" {unread} vote(s) not read are not compared." if unread else ""),
                                         detail=detail)
    return out


def _number_differences(rolls: list[dict], found: dict) -> tuple[dict, list, list, list]:
    """What the reader stored against the second reading, vote by vote: ({number: [what differs, in words]}, numbers
    missing from the series 1..n in every method (up to votes.MOST; a vote stated annulled is no gap), numbers above
    votes.MOST, signs of a vote that no marker numbers). Each vote is compared on how often the body marks it and how
    many of those markers carry an earlier result over, whether the annex heads it, and its form where the body or the
    annex states one."""
    stored = {r["number"]: r for r in rolls}
    void = set(found["annulled_in_body"])
    every = set(stored) | set(found["markers"]) | set(found["lists"]) | void
    out: dict = {}
    for n in sorted(every):
        said, r = [], stored.get(n)
        marked, carried, headed = found["occurrences"].get(n, 0), found["carried"].get(n, 0), found["lists"].count(n)
        status = f" ({found['status'][n]})" if n in found["status"] else ""
        if r is None:
            where = " and ".join(x for x, here in (("in the body", marked), ("stated annulled in the body", n in void), ("in the annex", headed)) if here)
            said.append(f"the reader stores no vote, the second reading finds it {where}{status}")
        else:
            if (r["markers"], r["carried"]) != (marked, carried):
                said.append(f"the reader stores {r['markers']} marker(s) ({r['carried']} carried over), the second reading finds {marked} ({carried} carried over)")
            if r["in_annex"] and not headed:
                said.append("the reader read a line for it in the annex, the second reading finds no heading")
            elif headed and not r["in_annex"]:
                said.append(f"the reader read no line for it in the annex, the second reading finds its heading{status}")
            for where, form in (("the body", found["body_forms"].get(n)), ("the annex", found["annex_forms"].get(n))):
                if form and form != r["form"]:
                    said.append(f"the reader stores the form {r['form']}, {where} states {form}")
        if headed > 1:
            said.append(f"the annex heads it {headed} times")
        if said:
            out[n] = said
    gaps, beyond = votes.series(every)
    return out, gaps, beyond, found["unnumbered"]


def run(legislature: int, *, kinds: list[str] | None = None, progress: Callable[[str, int], None] = lambda kind, done: None) -> Report:
    """Compute the named sitting checks (both when None) for every sitting read in bulk that has no current row, and
    remove the rows of sittings that are no longer read in bulk."""
    kinds = [kind for kind in KINDS if kinds is None or kind in kinds]
    report = Report()
    started = time.monotonic()
    held = {(sitting, kind): (pk, value) for pk, sitting, kind, value in
            SittingCheck.objects.filter(sitting__legislature=legislature, kind__in=kinds).values_list("pk", "sitting_id", "kind", "input_digest")}
    seen = set()
    for done, (listing, rolls) in enumerate(_units(legislature), start=1):
        sitting = listing.sitting
        inputs = [votes.COUNTER, sitting.snapshot.sha256, listing.reader_version, listing.refused, rolls]
        values = {kind: outcome.digest(RULES, kind, inputs) for kind in kinds}
        seen.update((sitting.pk, kind) for kind in kinds)
        stale = [kind for kind in kinds if held.get((sitting.pk, kind), (None, ""))[1] != values[kind]]
        for kind in kinds:
            report.current[kind] += kind not in stale
        if not stale:
            continue
        try:
            outcomes = {kind: known_reason(made, REASONS[kind], kind, VERDICTS) for kind, made in _outcomes(listing, rolls).items()}
        except CouldNotRun as exc:
            report.failed += [(kind, f"sitting {sitting.number}", "", str(exc)) for kind in stale]
            continue
        except OutcomeRefused as exc:  # a fault of the rules: nothing is stored for the sitting, which is named
            report.failed += [(kind, f"sitting {sitting.number}", "", f"the outcome was refused: {exc}") for kind in stale]
            continue
        except Exception as exc:  # noqa: BLE001 - not swallowed: listed with its kind, the command ends with an error
            report.failed += [(kind, f"sitting {sitting.number}", "", f"{type(exc).__name__}: {exc}") for kind in stale]
            continue
        with transaction.atomic():
            for kind in stale:
                o = outcomes[kind]
                SittingCheck.objects.update_or_create(sitting=sitting, kind=kind, defaults=dict(
                    methods=o.methods, verdict=o.verdict, summary=o.summary, measure=o.measure, detail=o.detail, input_digest=values[kind],
                    computed_at=timezone.now()))
                report.computed[kind] += 1
        progress("sitting checks", done)
    gone = [pk for where, (pk, _) in held.items() if where not in seen]
    if gone:
        for kind, n in Counter(SittingCheck.objects.filter(pk__in=gone).values_list("kind", flat=True)).items():
            report.removed[kind] = n
        SittingCheck.objects.filter(pk__in=gone).delete()
    for kind in kinds:
        report.seconds[kind] = time.monotonic() - started  # the two checks are made in one reading of each file
    return report



def totals(legislature: int) -> list[dict]:
    """Per sitting check: how many sittings have each verdict, from the stored rows, and the rows not comparable per
    reason class (`reasons`)."""
    rows = SittingCheck.objects.filter(sitting__legislature=legislature)
    found = Counter(rows.values_list("kind", "verdict"))
    by_reason = reason_counts(rows, list(KINDS), REASONS)
    out = []
    for kind, title in SittingCheck.KINDS:
        row = {"kind": kind, "title": title, **{verdict: found[(kind, verdict)] for verdict in VERDICTS}}
        row["total"] = sum(row[verdict] for verdict in VERDICTS)
        row["reasons"] = by_reason[kind]
        out.append(row)
    return out
