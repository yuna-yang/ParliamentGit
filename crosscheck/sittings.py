"""Run the cross-checks of the votes read in bulk: one unit per plenary sitting.

Two questions per sitting, each answered by the reader's stored rows and by a second reading of the stored file
(crosscheck.votes), with the verdicts of crosscheck.runner; a row that is not comparable names its reason class from
REASONS, and the rules of both checks have the version RULES, part of the digest of every row:

* vote-numbers: which votes does the report number? The stored votes, the distinct markers in the body with the votes
  it states annulled, and the headings of the lists in the annex (no answer when the report has no annex); and for
  each vote, how often the body marks it (and carries an earlier result over), whether the annex heads it, its form
  where either states one, whether it is annulled, and the numbers 1..n without a gap.
* vote-totals: for every stored vote, each place of the report read twice: the reader's stored counts at the vote,
  total, members who took part, counts in the annex and ballots against the second reading of the same place, and the
  status of each. Where both readings agree everywhere and only the body and the annex differ (as the reader also
  stores), the sources differ, with both printed values; any other difference is a disagreement. A vote not read is
  compared only on what the reader kept of it and is never counted as a vote compared.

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
RULES = "sittings-rules-0.3"
_REFUSED = "the vote reader refused the file of the report"
_UNREAD = "the second reading (as plain text) gives no text of the file"
REASONS = {
    "vote-numbers": {"reader-refused": _REFUSED, "second-reader-failed": _UNREAD},
    "vote-totals": {"reader-refused": _REFUSED, "second-reader-failed": _UNREAD,
                    "no-vote-read": "the report numbers votes and none of them was read (each is stored as not read, with its reason)",
                    "only-annulled": "every vote the reader stored for this sitting is stated annulled by the report: it prints no figure to compare",
                    "no-numbered-vote": "the vote reader stored no vote for this sitting, so there is nothing to compare (the check of the vote "
                                        "numbers says whether the report numbers any)"},
}
VERDICTS = (AGREE, DISAGREE, CONFLICT, UNANSWERED)  # no tolerance: the sitting checks state none
SHARES = "the stored file of the report, and nothing else"
NO_ANNEX = ("the report has no annex: it says so (“Dit verslag heeft geen bijlage”) and no heading of a list nor the title of an annex stands in it, "
            "so there is nothing to read there")
FIRST = "vote reader"


def _units(legislature: int):
    """(listing, stored votes with what the reader stored of each) for every sitting read in bulk."""
    listings = (ListedSitting.objects.filter(legislature=legislature, sitting__isnull=False).exclude(reader_version="")
                .select_related("sitting__snapshot").order_by("number"))
    cast: dict = defaultdict(Counter)
    for roll, choice in Ballot.objects.filter(roll_call__sitting__legislature=legislature, roll_call__origin="software").values_list("roll_call_id", "choice"):
        cast[roll][choice] += 1
    for listing in listings:
        rolls = [{"number": r.number, "form": r.form, "not_read": bool(r.not_read), "status": r.status, "names_not_printed": bool(r.names_not_printed),
                  "body": [r.body_yes, r.body_no, r.body_abstain], "body_total": r.body_total, "annex": [r.yes, r.no, r.abstain],
                  "ballots": [cast[r.pk]["yes"], cast[r.pk]["no"], cast[r.pk]["abstain"]], "conflicts": r.conflicts,
                  "markers": r.marked, "carried": r.carried, "in_annex": r.annex_index is not None, "body_index": r.body_index, "annex_index": r.annex_index}
                 for r in listing.sitting.roll_calls.filter(origin="software").order_by("number").annotate(
                     marked=Count("questions"), carried=Count("questions", filter=Q(questions__carried_over=True)))]
        yield listing, rolls


def _outcomes(listing: ListedSitting, rolls: list[dict]) -> dict[str, Outcome]:
    sitting = listing.sitting
    refused = listing.refused
    first = {"version": listing.reader_version, "reason": f"the reader refused the file: {refused}" if refused else "", "shares": SHARES}
    raw = outcome.load_copy(sitting.snapshot.sha256, f"the report of sitting {sitting.number}")
    names = ("vote markers in the text of the file, and votes it states annulled", "headings of the lists in the annex",
             "counts printed at the vote, second reading", "counts and names printed in the annex, second reading")
    try:
        found = votes.count(raw, sitting.snapshot.encoding or DEFAULT_ENCODING)
    except votes.SecondReadError as exc:
        none = [method(FIRST, **first)] + [method(name, votes.COUNTER, None, str(exc), SHARES) for name in names[:2]]
        return {kind: unanswered(none, "second-reader-failed", f"The second reading gives no text: {exc}") for kind in KINDS}
    out = {"vote-numbers": _numbers(listing, rolls, found, first, names)}
    out["vote-totals"] = _totals(listing, rolls, found, first, names)
    return out


def _numbers(listing: ListedSitting, rolls: list[dict], found: dict, first: dict, names: tuple) -> Outcome:
    """Which votes the report numbers: the reader's stored votes, the body's markers and the votes it states annulled,
    and the headings of the annex (no answer when the report has no annex)."""
    refused = listing.refused
    stored = [r["number"] for r in rolls]
    lists = [stored, sorted(set(found["markers"]) | set(found["annulled_in_body"])), None if found["no_annex"] else sorted(found["lists"])]
    keyed = lambda values: {str(n): v for n, v in sorted(values.items()) if v}  # noqa: E731 - JSON keys are text
    methods = [method(FIRST, answer=None if refused else {"count": len(stored), "numbers": stored, "in_body": keyed({r["number"]: r["markers"] for r in rolls}),
                                                          "carried": keyed({r["number"]: r["carried"] for r in rolls}),
                                                          "in_annex": [r["number"] for r in rolls if r["in_annex"]],
                                                          "forms": keyed({r["number"]: r["form"] for r in rolls}),
                                                          "annulled": [r["number"] for r in rolls if r["status"] == "annulled"]}, **first),
               method(names[0], votes.COUNTER, {"count": len(lists[1]), "numbers": lists[1], "in_body": keyed(found["occurrences"]), "carried": keyed(found["carried"]),
                                                "forms": keyed(found["body_forms"]), "annulled": found["annulled_in_body"],
                                                "unnumbered": found["unnumbered"]}, shares=SHARES),
               method(names[1], votes.COUNTER, None, NO_ANNEX, SHARES) if lists[2] is None else
               method(names[1], votes.COUNTER, {"count": len(lists[2]), "numbers": lists[2], "forms": keyed(found["annex_forms"]), "status": keyed(found["status"])},
                      shares=SHARES)]
    if refused:
        return unanswered(methods, "reader-refused", f"The reader refused the file; the second reading finds {len(lists[1])} marked vote(s) and "
                                                     f"{len(found['lists'])} list(s) in the annex.")
    compared = [numbers for numbers in lists if numbers is not None]
    by_vote, gaps, beyond, signs = _number_differences(rolls, found)
    if not (by_vote or gaps or beyond or signs) and all(numbers == stored for numbers in compared):
        if lists[2] is None:
            return Outcome(methods, AGREE, f"Two counts give the same {len(stored)} vote number(s)" + (", each marked as often in the body and of the same form" if stored else "")
                           + "; the report has no annex (it says so, and no heading of a list stands in it), so the annex cannot answer.")
        return Outcome(methods, AGREE, f"Three counts give the same {len(stored)} vote number(s)"
                       + (", each marked as often in the body, listed in the annex and of the same form." if stored else "."))
    words = []
    odd = sorted(n for n in set().union(*map(set, compared)) if not all(numbers.count(n) == 1 for numbers in compared))
    if odd:
        annex = f"{len(lists[2])} (lists in the annex)" if lists[2] is not None else "no list (the report has no annex)"
        words.append(f"The counts are {len(lists[0])} (reader), {len(lists[1])} (markers and votes stated annulled in the body) and {annex}; "
                     f"numbers not found once by every count: {', '.join(map(str, odd[:30]))}{' …' if len(odd) > 30 else ''}.")
    if by_vote:
        shown = list(by_vote.items())[:12]
        words.append("Vote by vote: " + "; ".join(f"vote {n}: {', '.join(said)}" for n, said in shown) + (" …" if len(by_vote) > len(shown) else "") + ".")
    if gaps:
        top = max(n for n in set().union(*map(set, compared), found["annulled_in_body"]) if n <= votes.MOST)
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
    return Outcome(methods, DISAGREE, " ".join(words), len(set(odd) | set(by_vote) | set(beyond)) + len(gaps) + len(signs))


def _empty(values):
    """None for figures none of which is printed, else the figures as a list."""
    return None if values is None or all(v is None for v in values) else list(values)


def _as_stored(r: dict) -> dict:
    """What the reader stored of one vote, by the place of the report: the counts at the vote, their total and the
    members who took part, the counts in the annex and the ballots counted (None where the report prints no names).

    The reader keeps no figure of members who took part of its own: it is stated by a conflict that prints it, or, for
    a vote without quorum whose body prints no counts, by the stored total, which is then that figure. After a block of
    counts the stored total is the block's, whether or not a sentence says as many took part: none is given here (see
    _took_part_open)."""
    body = _empty(r["body"])
    took = next((v["value"]["took_part"] for c in r["conflicts"] if c.get("unit") == "took-part" for v in c.get("values", [])
                 if isinstance(v.get("value"), dict) and "took_part" in v["value"]), None)
    if took is None and r["status"] == "no-quorum" and body is None:
        took = r["body_total"]  # no block of counts: the stored total is the members who took part, where printed
    names = r["ballots"] if r["form"] == "named" and not (r["names_not_printed"] or r["not_read"] or r["status"] == "annulled") else None
    return {"status": r["status"], "body": body, "total": r["body_total"] if body is not None else None, "took_part": took, "annex": _empty(r["annex"]), "names": names}


def _as_read(n: int, found: dict) -> dict:
    """What the second reading finds of vote n, with the same keys as _as_stored."""
    annulled = n in found["annulled_in_body"] or found["status"].get(n) == "annulled"
    status = "annulled" if annulled else found["status"].get(n) or ("no-quorum" if n in found["no_quorum"] else "")
    return {"status": status, "body": _empty(found["at_vote"].get(n)), "total": found["totals"].get(n), "took_part": found["took_part"].get(n),
            "annex": _empty(found["in_annex"].get(n)), "names": found["names"].get(n)}


_PLACES = {"body": "the counts at the vote", "total": "the total printed at the vote", "took_part": "the members who took part", "annex": "the counts in the annex"}
_STATUS_WORDS = {"": "taken", "annulled": "annulled", "no-quorum": "quorum not reached"}
PARTLY = "not read, compared in part"


def _took_part_open(r: dict, stored: dict) -> bool:
    """Whether the stored row leaves open if a figure of members who took part is printed: a vote without quorum whose
    body prints a block of counts, with no conflict on who took part. The reader then stores the same whether the
    report says only that the quorum is not reached or that as many members took part as the block's total."""
    return (stored["status"] == "no-quorum" and stored["body"] is not None and stored["took_part"] is None
            and not any(c.get("unit") == "took-part" for c in r["conflicts"]))


def _differs(k: str, r: dict, stored: dict, read: dict) -> str:
    """How place k differs between the stored row and the second reading, in words, or "" where it does not."""
    if k == "took_part" and _took_part_open(r, stored):
        if read["took_part"] in (None, stored["total"]):
            return ""
        return f"{_PLACES[k]} stored none apart from the total {_shown(stored['total'])}, read a second time {_shown(read['took_part'])}"
    return "" if stored[k] == read[k] else f"{_PLACES[k]} stored {_shown(stored[k])}, read a second time {_shown(read[k])}"


def _shown(values) -> str:
    return "none" if values is None else "/".join("–" if v is None else str(v) for v in values) if isinstance(values, list) else str(values)


def _compare(r: dict, stored: dict, read: dict) -> tuple[list[str], list[str], str]:
    """(what the two readings give differently, in words; the units on which the body and the annex differ while both
    readings agree, as the reader names them: counts, total, took-part; why the vote is not compared, or "")."""
    # The reader stores "quorum not reached" only for a vote it read; "annulled" also for a vote it did not read.
    found = "" if r["not_read"] and read["status"] == "no-quorum" else read["status"]
    if stored["status"] != found:
        mine = "not annulled" if r["not_read"] and not stored["status"] else _STATUS_WORDS.get(stored["status"], stored["status"])
        return [f"the reader stores it {mine}, the second reading finds it {_STATUS_WORDS.get(found, found)}"], [], ""
    if stored["status"] == "annulled":
        return [], [], "annulled"
    keys = [k for k in _PLACES if not r["not_read"] or stored[k] is not None]
    said = [words for k in keys for words in [_differs(k, r, stored, read)] if words]
    if r["form"] == "named" and not r["not_read"]:
        if stored["names"] is None:
            if read["names"] is not None and read["names"] == read["annex"]:
                said.append(f"the reader stores no names (the report prints none, it says), the second reading counts {_shown(read['names'])} names, as many as the annex prints")
        elif stored["names"] != read["names"]:
            said.append(f"the ballots stored {_shown(stored['names'])}, the names counted in the annex {_shown(read['names'])}")
    if r["not_read"]:  # compared on what the reader kept of it only, and never counted as a vote compared
        return said, [], "" if said else PARTLY if keys else "not read"
    if said:
        return said, [], ""
    body, annex, total, took = read["body"], read["annex"], read["total"], read["took_part"]
    units = []
    if body is not None and annex is not None and body != annex:
        units.append("counts")
    if total is not None and body is not None and None not in body and total != sum(body):
        units.append("total")
    if took is not None:
        whole = total if total is not None else sum(annex) if annex is not None and None not in annex else None
        if whole is not None and took != whole:
            units.append("took-part")
    if stored["names"] is not None and annex is not None and stored["names"] != annex:
        said.append(f"the annex prints the counts {_shown(annex)} and {_shown(stored['names'])} names under them")
    mine, theirs = set(units), {c.get("unit") for c in r["conflicts"]} - {"references"}
    for unit in sorted(theirs - mine):
        said.append(f"the reader stores the sources differ on {unit}, the second reading finds them the same")
    for unit in sorted(mine - theirs):
        said.append(f"the second reading finds the sources differ on {unit}, the reader stores no such difference")
    return said, ([] if said else units), ""


def _printed_at(n: int, read: dict, form: str, where: str) -> str:
    """The figures of vote n that one place prints, in words."""
    if where == "body":
        parts = ([f"{read['body'][0]} members counted"] if form == "count" else
                 [f"{read['body'][0]} yes, {read['body'][1]} no, {read['body'][2]} abstentions"] if read["body"] is not None else [])
        parts += [f"a total of {read['total']}"] if read["total"] is not None else []
        parts += [f"{read['took_part']} members who took part"] if read["took_part"] is not None else []
    else:
        parts = ([f"{read['annex'][0]} members counted"] if form == "count" else
                 [f"{read['annex'][0]} yes, {read['annex'][1]} no, {read['annex'][2]} abstentions"] if read["annex"] is not None else [])
        parts += [f"{sum(read['names'])} names"] if form == "named" and read["names"] is not None else []
    return f"for vote {n}: " + ", ".join(parts)


def _totals(listing: ListedSitting, rolls: list[dict], found: dict, first: dict, names: tuple) -> Outcome:
    """For every vote stored: the reader's stored figures against the second reading of each place of the report, and
    the body against the annex where both readings agree."""
    refused = listing.refused
    stored = {r["number"]: _as_stored(r) for r in rolls}
    read = {r["number"]: _as_read(r["number"], found) for r in rolls}
    answered = bool(rolls) and not refused
    methods = [method("vote reader: the figures it stored (at the vote, in the annex, and the ballots counted per answer)", listing.reader_version,
                      {str(n): v for n, v in stored.items()} if answered else None, first["reason"], SHARES),
               method(names[2], votes.COUNTER, {str(n): {k: v[k] for k in ("status", "body", "total", "took_part")} for n, v in read.items()} if answered else None,
                      shares=SHARES),
               method(names[3], votes.COUNTER, None, NO_ANNEX, SHARES) if found["no_annex"] else
               method(names[3], votes.COUNTER, {str(n): {k: v[k] for k in ("annex", "names")} for n, v in read.items()} if answered else None, shares=SHARES)]
    void = sum(r["status"] == "annulled" for r in rolls)
    unread = sum(r["not_read"] and r["status"] != "annulled" for r in rolls)
    detail = {"votes_read": len(rolls) - unread - void, "votes_not_read": unread, "votes_annulled": void}
    if refused:
        return unanswered(methods, "reader-refused", "The reader refused the file.", detail)
    if not rolls:
        return unanswered(methods, "no-numbered-vote", "The sitting has no vote.", detail)
    differ, conflicts, left = {}, {}, {}
    index_unread = {r["number"]: r["not_read"] and r["status"] != "annulled" for r in rolls}
    for r in rolls:
        said, units, why = _compare(r, stored[r["number"]], read[r["number"]])
        if said:
            differ[r["number"]] = said
        elif units:
            conflicts[r["number"]] = units
        elif why:
            left[str(r["number"])] = why
    detail["not_compared"] = left
    compared = detail["votes_read"]  # a vote not read is never counted as a vote compared, whatever the reader kept of it
    taken = [r for r in rolls if str(r["number"]) not in left and not r["not_read"]]
    fewer = ((sum(r["names_not_printed"] for r in taken), "print no names (the reader stores none, and the second reading counts fewer names than "
              "the annex prints): their counts are compared without ballots"),
             (sum(stored[r["number"]]["body"] is None for r in taken), "print no count at the vote: they are compared on what the annex prints"))
    partly = [n for n, w in left.items() if w == PARTLY]
    notes = ("".join(f" {k} {what}, not compared." for k, what in ((void, "annulled"), (sum(w == "not read" for w in left.values()), "not read")) if k)
             + (f" {len(partly)} not read (vote{'s' if len(partly) > 1 else ''} {', '.join(partly)}): compared only on the figures the reader kept for "
                f"{'them' if len(partly) > 1 else 'it'}, which the second reading gives the same; the body is not compared with the annex for "
                f"{'them' if len(partly) > 1 else 'it'}." if partly else "")
             + (" The report has no annex: each vote is compared on what is printed at the vote." if found["no_annex"] else
                "".join(f" {k} vote(s) {what}." for k, what in fewer if k)))
    if not compared and not differ:
        return unanswered(methods, "no-vote-read" if unread else "only-annulled",
                          f"No vote of this sitting was read ({unread} stored as not read)." if unread else f"Every vote of this sitting is stated annulled ({void}).", detail)
    told = "; ".join(f"vote {n} ({', '.join(units)})" for n, units in conflicts.items())
    if differ:
        shown = list(differ.items())[:12]
        unread_differ = sum(index_unread[n] for n in differ)
        parts = ([f"{len(differ) - unread_differ} of {compared} vote(s) compared"] if len(differ) > unread_differ else []) + (
            [f"{unread_differ} vote(s) not read (compared only on what the reader kept for them)"] if unread_differ else [])
        return Outcome(methods, DISAGREE, f"The figures differ for {' and '.join(parts)}: "
                       + "; ".join(f"vote {n}: {', '.join(said)}" for n, said in shown) + (" …" if len(differ) > len(shown) else "") + "."
                       + (f" The body and the annex also print different figures, each read the same way twice, for {told}." if conflicts else "") + notes,
                       len(differ), detail)
    if conflicts:
        readers = [f"vote reader ({listing.reader_version})", f"second reading of the plain text ({votes.COUNTER})"]
        form = {r["number"]: r["form"] for r in rolls}
        index = {r["number"]: r for r in rolls}
        detail["conflicts"] = [{"vote": n, "units": units} for n, units in conflicts.items()]
        detail["printed"] = [
            {"source": source, "value": "; ".join(_printed_at(n, read[n], form[n], where) for n in conflicts), "read_by": readers,
             "place": "; ".join(f"vote {n}: paragraph {index[n][key]} as the vote reader numbers them, line {found[at].get(n)} of the plain text" for n in conflicts)}
            for source, where, key, at in (("body of the report", "body", "body_index", "marked_at"), ("annex of the report", "annex", "annex_index", "headed_at"))]
        return Outcome(methods, CONFLICT, f"For {len(conflicts)} of {compared} vote(s) compared the body and the annex of the report print different figures: "
                       f"{told}. Each figure is read the same way by the reader and by the second reading; the other votes agree." + notes,
                       len(conflicts), detail)
    return Outcome(methods, AGREE, f"For each of the {compared} vote(s) compared, the figures the reader stored and the second reading are the same at every "
                   "place of the report that prints them (at the vote, in the annex, the names), and the body and the annex print the same figures." + notes,
                   detail=detail)


def _number_differences(rolls: list[dict], found: dict) -> tuple[dict, list, list, list]:
    """What the reader stored against the second reading, vote by vote: ({number: [what differs, in words]}, numbers
    missing from the series 1..n in every method (up to votes.MOST; a vote stated annulled is no gap), numbers above
    votes.MOST, signs of a vote that no marker numbers). Each vote is compared on how often the body marks it and how
    many of those markers carry an earlier result over, whether the annex heads it, its form where the body or the
    annex states one, and whether it is annulled."""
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
            stated = [x for x, here in (("in the body", n in void), ("in the annex", found["status"].get(n) == "annulled")) if here]
            if (r["status"] == "annulled") != bool(stated):
                said.append(f"the reader does not store it annulled, the second reading finds it stated annulled {' and '.join(stated)}" if stated else
                            "the reader stores it annulled, the second reading finds no statement that it is")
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
