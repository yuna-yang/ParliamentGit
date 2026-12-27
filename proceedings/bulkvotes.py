"""Bring in every vote of the plenary sittings of a legislature.

The Chamber's list of sittings is asked for first (one request) and stored row by row. Then, sitting by sitting, the
integral report is taken from the archive when a copy is there, otherwise from the official site at the pace it asks
for, and every vote the report numbers is read by proceedings.votereader. One sitting per transaction.

Nobody checks these readings: a vote is stored with the origin "software" and the reader's version, a vote the reader
could not read is stored as not read with the reason and without ballots, and a file that is not the report of the
sitting is refused whole. A sitting that was read for a case file is never touched here: its votes are an editor's.

A refused file was not read: the next run asks the site for that report again (a newer reader first tries the stored
copy). And a run answers for the state of its range, not only for what it did itself: the sittings still refused and
the votes still stored as not read are counted at the end of every run (stored_problems), whoever stored them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from django.db import DatabaseError, InterfaceError, OperationalError, transaction
from django.utils import timezone

from sources import archive
from sources.fetch import FetchError, FetchPolicy
from sources.importer import ImportErrorReport, ImportResult, acquire
from sources.manifest import SourceSpec
from sources.models import SourceSnapshot

from .models import Ballot, ListedSitting, Member, RollCall, Sitting, VoteQuestion, VoteReference
from .report import _MONTHS_NL, DEFAULT_ENCODING, ReportParseError
from .sittinglist import LIST_URL, SittingListError, parse_sitting_list
from .votereader import CHOICES, READER_VERSION, SittingVotes, paragraphs, read_votes

JURISDICTION, CHAMBER = "BE", "K"
LIST_KIND, REPORT_KIND = "plenary-list", "plenary-report"
# read: the report was read and stored (its votes may include some that were not read). refused: the file was stored
# and is not taken for the report of this sitting. failed: the request failed, or the archived copy cannot be read.
OUTCOMES = ("read", "fresh", "curated", "not-available", "refused", "failed")
PROBLEMS = ("refused", "failed")
READ_SECONDS = 2.0  # per report, beside the pause: an allowance for the download and the writing, not a measurement


class ListUnavailable(RuntimeError):
    """The list of sittings could not be obtained or read: nothing was done."""


class _DatabaseLost(Exception):
    pass


class _Curated(Exception):
    """Raised inside the storing transaction when an editor's import of the same sitting arrived meanwhile."""


@dataclass
class VoteReport:
    counts: dict = field(default_factory=lambda: dict.fromkeys(OUTCOMES, 0))
    listed: int = 0
    requests: int = 0  # reports asked of the site: what the limit counts (the request for the list is not counted)
    waiting: int = 0  # with archive_only: sittings whose report would have to be asked of the site
    votes_read: int = 0
    votes_not_read: int = 0
    votes_annulled: int = 0  # stated annulled by the report: stored with no result and no ballot
    votes_no_quorum: int = 0  # of the votes read: the report states that the quorum was not reached
    votes_conflicts: int = 0  # of the votes read: the report prints a value twice differently (both are kept)
    votes_names_not_printed: int = 0  # of the votes read: the report prints their counts and no names
    questions_not_read: int = 0  # questions of which a part is not read (a carry-over, document numbers), with the reason
    questions: int = 0
    ballots: int = 0
    notes: int = 0  # what the reader met in the reports read by this run and could not place
    # What is stored for the sittings of the range when the run ends, by this run or an earlier one (stored_problems).
    # None when the run could not look: the database was lost.
    stored_refused: list | None = None  # (sitting number, reason)
    stored_not_read: list | None = None  # (sitting number, vote number, reason)
    problems: list = field(default_factory=list)  # (sitting number, outcome, message)
    stopped: str = ""
    limit_reached: bool = False


def _check(legislature: int, first: int, last: int, *limits: int) -> None:
    if not (1 <= legislature <= 999 and 1 <= first <= last <= 9999):
        raise ValueError("legislature must be 1-999 and 1 <= first <= last <= 9999")
    if min(limits) < 0:
        raise ValueError("the limits must not be negative")


def case_file_sitting(listing: ListedSitting) -> Sitting | None:
    """The stored sitting of this number when it was not read by this step: it was read for a case file."""
    sitting = Sitting.objects.filter(jurisdiction=listing.jurisdiction, chamber=listing.chamber, legislature=listing.legislature,
                                     number=listing.number).first()
    if sitting is not None and not (listing.sitting_id == sitting.pk and listing.reader_version):
        return sitting
    return None


def _snapshot(listing: ListedSitting) -> SourceSnapshot | None:
    return SourceSnapshot.objects.filter(url=listing.report_url, kind=REPORT_KIND).order_by("-retrieved_at", "-id").first()


def classify(listing: ListedSitting, refetch: bool = False) -> str:
    """What a run does with one listed sitting: curated, not-available, fresh, archive (read the stored copy, no
    request) or request. A stored copy is read as it is unless the list prints another state for the report than when
    it was last read (a provisional version that became definitive): then, and with refetch, the site is asked. A
    sitting whose file this version of the reader refused is never up to date: it is asked for again."""
    if case_file_sitting(listing) is not None:
        return "curated"
    if listing.status_printed.lower().startswith("nog niet beschikbaar"):
        return "not-available"
    if refetch:
        return "request"
    if listing.refused and listing.reader_version == READER_VERSION:
        return "request"  # this reader refused the stored copy: it was not read, and only another answer of the site can be
    same_status = listing.read_status_printed == listing.status_printed
    if listing.reader_version == READER_VERSION and same_status:
        return "fresh"
    if _snapshot(listing) is not None and (same_status or not listing.read_status_printed):
        return "archive"
    return "request"


def _listings(legislature: int, first: int, last: int):
    return ListedSitting.objects.filter(jurisdiction=JURISDICTION, chamber=CHAMBER, legislature=legislature, number__gte=first,
                                        number__lte=last).order_by("number")


def plan(legislature: int, first: int = 1, last: int = 9999, *, limit: int = 0, refetch: bool = False, policy: FetchPolicy | None = None) -> dict:
    """What import_votes would do, without a request, from the list as last stored. listed is None when no list of
    this legislature is stored: the number of reports is then not known before the list is asked for."""
    _check(legislature, first, last, limit)
    policy = policy or FetchPolicy.from_settings()
    out = {"listed": None, "list_read_at": None, "curated": 0, "not-available": 0, "fresh": 0, "archive": 0, "request": 0, "beyond-limit": 0,
           "refused": 0, "not-read": 0}  # refused: of the reports to ask for, those an earlier run refused. not-read: votes stored as not read.
    rows = list(_listings(legislature, first, last).select_related("listed_in"))
    everything = ListedSitting.objects.filter(jurisdiction=JURISDICTION, chamber=CHAMBER, legislature=legislature)
    if everything.exists():
        out["listed"] = len(rows)
        out["list_read_at"] = max(row.listed_in.retrieved_at for row in everything.select_related("listed_in"))
    for row in rows:
        kind = classify(row, refetch)
        if kind == "request" and limit and out["request"] >= limit:
            kind = "beyond-limit"
        out[kind] += 1
        out["refused"] += kind == "request" and bool(row.refused)
    out["not-read"] = len(stored_problems(legislature, first, last)[1])
    # The list itself is one request, before any report.
    out["pause"] = policy.min_interval
    out["seconds"] = round((1 + out["request"]) * policy.min_interval + out["request"] * READ_SECONDS)
    return out


def stored_problems(legislature: int, first: int = 1, last: int = 9999) -> tuple[list, list]:
    """What is stored for the sittings of the range and was not read, whichever run stored it: the sittings whose file
    was refused [(sitting number, reason)] and the votes stored as not read [(sitting number, vote number, reason)].
    Votes of case files are an editor's and are not counted."""
    refused = list(_listings(legislature, first, last).exclude(refused="").values_list("number", "refused"))
    unread = RollCall.objects.filter(
        origin="software", sitting__jurisdiction=JURISDICTION, sitting__chamber=CHAMBER, sitting__legislature=legislature,
        sitting__number__gte=first, sitting__number__lte=last).exclude(not_read="")
    return refused, list(unread.order_by("sitting__number", "number").values_list("sitting__number", "number", "not_read"))


def fetch_list(legislature: int, policy: FetchPolicy) -> int:
    """Ask the site for the list of sittings, store the copy and one row per sitting. Returns how many it lists."""
    url = LIST_URL.format(legislature=legislature)
    try:
        snapshot, raw = acquire(SourceSpec(kind=LIST_KIND, url=url, language="nl"), offline=False, policy=policy,
                                result=ImportResult(code=f"{legislature}K sittings"))
        rows = parse_sitting_list(raw, legislature, encoding=snapshot.encoding or "iso-8859-1")
    except (FetchError, ImportErrorReport, archive.ArchiveError) as exc:
        raise ListUnavailable(f"the list of sittings could not be obtained: {exc}") from exc
    except SittingListError as exc:
        raise ListUnavailable(f"{url} (the copy is kept as evidence): {exc}") from exc
    with transaction.atomic():
        for row in rows:
            ListedSitting.objects.update_or_create(
                jurisdiction=JURISDICTION, chamber=CHAMBER, legislature=legislature, number=row.number,
                defaults=dict(held_on=row.held_on, day_printed=row.day_printed, status_printed=row.status_printed, report_url=row.report_url,
                              listed_in=snapshot))
    return len(rows)


def import_votes(legislature: int, first: int = 1, last: int = 9999, *, limit: int = 0, refetch: bool = False, list_only: bool = False,
                 archive_only: bool = False, stop_after_failures: int = 5, stop_after_refused: int = 5, policy: FetchPolicy | None = None,
                 log: Callable[[dict], None] = lambda entry: None) -> VoteReport:
    """limit: ask the site for at most this many reports (0 = all). A report read from the archive, or left alone, is
    not counted, so the same command with the same limit goes on where the last run stopped.
    archive_only: make no request at all. The list is the one stored, and only the reports whose copy is in the archive
    are read (after a change of the reader, or to read copies stored by another step); the others are counted as waiting.
    The report also says what is stored for the range and not read when the run ends (stored_refused, stored_not_read)."""
    _check(legislature, first, last, limit, stop_after_failures, stop_after_refused)
    if archive_only and (refetch or list_only):
        raise ValueError("archive_only makes no request: it goes with neither refetch nor list_only")
    report = VoteReport()
    database_lost = _run(report, legislature, first, last, limit=limit, refetch=refetch, list_only=list_only, archive_only=archive_only,
                         stop_after_failures=stop_after_failures, stop_after_refused=stop_after_refused, policy=policy, log=log)
    if not list_only and not database_lost:
        report.stored_refused, report.stored_not_read = stored_problems(legislature, first, last)
    return report


def _run(report: VoteReport, legislature: int, first: int, last: int, *, limit: int, refetch: bool, list_only: bool, archive_only: bool,
         stop_after_failures: int, stop_after_refused: int, policy: FetchPolicy | None, log: Callable[[dict], None]) -> bool:
    """The run itself, written into report. Returns whether it stopped because the database could not be reached."""
    policy = policy or FetchPolicy.from_settings()  # one policy for the whole run, so the pause between requests holds
    if archive_only:
        report.listed = ListedSitting.objects.filter(jurisdiction=JURISDICTION, chamber=CHAMBER, legislature=legislature).count()
        if not report.listed:
            raise ListUnavailable(f"no list of the sittings of legislature {legislature} is stored; store it first with --list-only (one request)")
    else:
        report.listed = fetch_list(legislature, policy)
        log({"list": LIST_URL.format(legislature=legislature), "listed": report.listed, "at": timezone.now().isoformat(timespec="seconds")})
    if list_only:
        return False
    members: dict[str, Member] = {}
    failure_run = refused_run = 0
    at = f"legislature {legislature}"
    try:
        for listing in _listings(legislature, first, last):
            at = f"sitting {listing.number}"
            kind = classify(listing, refetch)
            if kind in ("curated", "not-available", "fresh"):
                report.counts[kind] += 1
                continue
            if kind == "request" and archive_only:
                report.waiting += 1
                continue
            if kind == "request" and limit and report.requests >= limit:
                report.stopped, report.limit_reached = f"the limit of {limit} requests was reached; run again to go on", True
                return False
            outcome, message, requested, found = read_sitting(listing, policy, use_archive=kind == "archive", members=members)
            report.requests += requested
            report.counts[outcome] += 1
            if outcome in PROBLEMS:
                report.problems.append((listing.number, outcome, message))
            if found is not None:
                report.votes_read += found["read"]
                report.votes_not_read += len(found["not_read"])
                report.votes_annulled += found["annulled"]
                report.votes_no_quorum += found["no_quorum"]
                report.votes_conflicts += found["conflicts"]
                report.votes_names_not_printed += found["names_not_printed"]
                report.questions_not_read += found["questions_not_read"]
                report.questions += found["questions"]
                report.ballots += found["ballots"]
                report.notes += len(found["notes"])
            log({"sitting": listing.number, "held_on": listing.held_on.isoformat(), "outcome": outcome, "message": message, "requested": requested,
                 "votes": found and {"read": found["read"], "annulled": found["annulled"], "no_quorum": found["no_quorum"], "conflicts": found["conflicts"],
                                     "names_not_printed": found["names_not_printed"], "questions_not_read": found["questions_not_read"],
                                     "questions": found["questions"], "ballots": found["ballots"],
                                     "not_read": [{"vote": number, "reason": reason} for number, reason in found["not_read"]],
                                     "notes": found["notes"]},
                 "at": timezone.now().isoformat(timespec="seconds")})
            if not requested:
                continue  # nothing was asked of the site, so nothing was learnt about its state
            failure_run = failure_run + 1 if outcome == "failed" else 0
            refused_run = refused_run + 1 if outcome == "refused" else 0
            if stop_after_failures and failure_run >= stop_after_failures:
                report.stopped = f"{failure_run} requests in a row failed: the site or the connection is in trouble, stopped to avoid hammering it"
                return False
            if stop_after_refused and refused_run >= stop_after_refused:
                report.stopped = (f"{refused_run} answers in a row were not the report asked for: the site may be answering with something else "
                                  "(maintenance, a block); stopped. The refused files are kept as evidence and their sittings hold no vote; "
                                  f"a later run asks for those reports again (to go on past them now: --from {listing.number + 1})")
                return False
    except KeyboardInterrupt:
        report.stopped = f"interrupted by the user at {at}; run again to continue"
    except (_DatabaseLost, OperationalError, InterfaceError) as exc:
        detail = str(exc) if isinstance(exc, _DatabaseLost) else f"{type(exc).__name__}: {exc}"
        report.stopped = f"the database could not be reached at {at} ({detail}); run again to continue"
        return True
    return False


_WEEKDAYS_NL = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")  # date.weekday() order
# The closing line of a report, as a whole paragraph: "De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur."
# In the 158 reports of legislature 56 it prints a date in 18 (with and without "op"; s78 without the year), and the
# next sitting in "De vergadering wordt gesloten. Volgende vergadering …", which this pattern does not take.
_CLOSING_NL = re.compile(r"^De vergadering wordt gesloten (?:op )?(" + "|".join(_WEEKDAYS_NL) + r") (\d{1,2}) ([a-z]+)(?: (\d{4}))? om \d{1,2}[.:]\d{2} uur\.?$",
                         re.I)


def _closing_dates(raw: bytes, encoding: str, dated: date) -> list[tuple[str, str, date | None, bool]]:
    """The dated closing lines of a report: (the words printed, the weekday printed, the date they give or None when it
    is no date, whether a year is printed). A line that prints no year is read in the year of the report's own date
    line, or in the next year when that would put it before the date line (a sitting of 31 December closed on 1 January)."""
    lines = []
    for p in paragraphs(raw, encoding):
        m = _CLOSING_NL.match(p.text) if p.role == "para" else None
        if not m:
            continue
        weekday, day, month, year = m.groups()
        number = _MONTHS_NL.get(month.lower()) or 0
        try:
            on = date(int(year) if year else dated.year, number, int(day))
            if not year and on < dated:
                on = date(dated.year + 1, number, int(day))
        except ValueError:
            on = None
        lines.append((" ".join(g for g in m.groups() if g).lower(), weekday.lower(), on, bool(year)))
    return lines


def _closing_mismatch(listing: ListedSitting, dated: date, raw: bytes, encoding: str) -> str:
    """Why the closing line of a report dated another day (its date line: dated) does not print the listed date; empty
    when it does. The date it gives, its year taken from the date line when it prints none, and its weekday must be the
    listed date's; every dated closing line must give the same date."""
    lines = _closing_dates(raw, encoding, dated)
    if not lines:
        return "no closing line of it prints a date"
    for words, _, on, _ in lines:
        if on is None:
            return f"its closing line prints “{words}”, which is not a date"
    if len({(weekday, on) for _, weekday, on, _ in lines}) > 1:
        return f"its closing lines print different dates ({', '.join(f'“{w}”' for w, _, _, _ in lines)})"
    words, weekday, on, year_printed = lines[0]
    if (weekday, on) != (_WEEKDAYS_NL[listing.held_on.weekday()], listing.held_on):
        given = "" if year_printed else f" ({on.isoformat()} in the year of its date line)"
        return f"its closing line prints “{words}”{given}, not the listed date"
    return ""


def _closing_printed(raw: bytes, encoding: str, dated: date) -> str:
    """The dated closing lines a report prints, in words for a reason; empty when it prints none."""
    printed = list(dict.fromkeys(words for words, _, _, _ in _closing_dates(raw, encoding, dated)))
    if not printed:
        return ""
    return f" (its closing line{'s print' if len(printed) > 1 else ' prints'} {', '.join(f'“{w}”' for w in printed)})"


def _refusal(listing: ListedSitting, found: SittingVotes, raw: bytes, encoding: str) -> str:
    """Why a file that reads as a report is not taken for the report of this sitting; empty when it is. Every report
    prints the date of its sitting (17 of 17 measured): a page without one is an answer of another kind, however long,
    and must not be stored as a sitting without votes. A report dated another day than the list gives is taken when
    its own closing line prints the listed date: a sitting closed on a later day, which the Chamber lists
    under that day (sitting 78 of legislature 56)."""
    if found.held_on is None:
        return (f"the file prints no date line of a sitting (such as “Donderdag 4 december 2025”) where a plenary report prints one: "
                f"not taken for the report of sitting {listing.number}")
    if found.held_on != listing.held_on:
        # A sitting closes on the day it opened or later: a list that gives an earlier day than the report is not explained.
        closing = (_closing_mismatch(listing, found.held_on, raw, encoding) if listing.held_on > found.held_on
                   else "the list gives an earlier day than the report's date line" + _closing_printed(raw, encoding, found.held_on))
        if closing:
            return f"the report is dated {found.held_on.isoformat()}, the list gives {listing.held_on.isoformat()} for sitting {listing.number}; {closing}"
    named = [number for legislature, number in found.criv if legislature == listing.legislature]
    if found.criv and listing.number not in named:
        return (f"the report names {', '.join(f'CRIV {legislature} PLEN {number:03d}' for legislature, number in found.criv)}, "
                f"not sitting {listing.number} of legislature {listing.legislature}")
    return ""


def read_sitting(listing: ListedSitting, policy: FetchPolicy, *, use_archive: bool, members: dict | None = None) -> tuple[str, str, bool, dict | None]:
    """Obtain the report of one sitting, read its votes and store them: (outcome, message, whether a request was
    made, what was stored or None)."""
    requested = False
    try:
        snapshot = _snapshot(listing) if use_archive else None
        if snapshot is not None:
            raw = archive.load(snapshot.sha256)
        else:
            requested = True
            snapshot, raw = acquire(SourceSpec(kind=REPORT_KIND, url=listing.report_url), offline=False, policy=policy,
                                    result=ImportResult(code=f"{listing.legislature}K sitting {listing.number}"))
        refused, found = "", None
        try:
            found = read_votes(raw, encoding=snapshot.encoding or DEFAULT_ENCODING)
            refused = _refusal(listing, found, raw, snapshot.encoding or DEFAULT_ENCODING)
        except ReportParseError as exc:
            refused = str(exc)
        with transaction.atomic():
            current = ListedSitting.objects.select_for_update().get(pk=listing.pk)
            if case_file_sitting(current) is not None:
                raise _Curated
            stored = store_sitting(current, snapshot, None if refused else found, refused, members if members is not None else {})
    except _Curated:
        return "curated", f"sitting {listing.number} was read for a case file meanwhile; not touched", requested, None
    except (FetchError, ImportErrorReport) as exc:
        return "failed", str(exc), True, None
    except archive.ArchiveError as exc:
        return "failed", f"sitting {listing.number}: {type(exc).__name__}: {exc}", requested, None
    except (OperationalError, InterfaceError) as exc:
        raise _DatabaseLost(f"{type(exc).__name__}: {exc}") from exc
    except DatabaseError as exc:  # a value the database refuses is this sitting's problem, not the run's
        if members is not None:
            members.clear()  # a name created in the transaction that was rolled back is no longer stored
        return "failed", (f"sitting {listing.number}: the database refused the votes of this sitting ({type(exc).__name__}: {exc}); "
                          "nothing was written for it"), requested, None
    if refused:
        return "refused", f"{listing.report_url} (snapshot {snapshot.sha256[:12]} kept as evidence): {refused}", requested, None
    note = f"{stored['read']} vote(s) read, {len(stored['not_read'])} not read" + ("" if requested else "; from the archive")
    return "read", note, requested, stored


def store_sitting(listing: ListedSitting, snapshot: SourceSnapshot, found: SittingVotes | None, refused: str, members: dict) -> dict:
    """Write one sitting as read in bulk, replacing what an earlier bulk reading stored for it. Runs in the caller's
    transaction. found is None for a refused file: the sitting is then stored with the copy and no vote."""
    sitting, _ = Sitting.objects.update_or_create(
        jurisdiction=listing.jurisdiction, chamber=listing.chamber, legislature=listing.legislature, number=listing.number,
        defaults=dict(held_on=listing.held_on, part_printed=found.part_printed if found else "", snapshot=snapshot,
                      # A report taken although dated another day (its closing line prints the listed one) keeps its own date.
                      report_dated=found.held_on if found and found.held_on != listing.held_on else None))
    sitting.roll_calls.filter(origin="software").delete()
    out = {"read": 0, "annulled": 0, "no_quorum": 0, "conflicts": 0, "names_not_printed": 0, "not_read": [], "questions": 0, "questions_not_read": 0,
           "ballots": 0, "notes": list(found.notes) if found else []}
    for vote in found.votes if found else []:
        roll = RollCall.objects.create(
            sitting=sitting, number=vote.number, yes=vote.yes, no=vote.no, abstain=vote.abstain, body_yes=vote.body_yes, body_no=vote.body_no,
            body_abstain=vote.body_abstain, body_total=vote.body_total,
            # Agree: the figures were printed twice, at the vote and in the annex, and compared; a figure printed once
            # (a count of a report without annex, a count whose body prints no figure) has nothing to agree with.
            totals_agree=not (vote.not_read or vote.status or vote.conflicts or vote.names_not_printed) and None not in (vote.body_yes, vote.yes),
            body_index=vote.body_index,
            annex_index=vote.annex_index, origin="software", reader_version=READER_VERSION, form=vote.form, not_read=vote.not_read,
            status=vote.status, remarks=vote.remarks, group_totals=vote.group_totals, names_not_printed=vote.names_not_printed,
            conflicts=vote.conflicts)
        for q in vote.questions:
            question = VoteQuestion.objects.create(
                roll_call=roll, index=q.index, carried_over=q.carried_over, question_nl=q.question_nl, question_fr=q.question_fr,
                question_index=q.question_index, heading=q.heading, heading_index=q.heading_index, anchor=q.anchor, outcome_nl=q.outcome_nl,
                outcome_fr=q.outcome_fr, outcome_index=q.outcome_index, kind=q.kind, kind_evidence=q.kind_evidence[:80], not_read=q.not_read)
            VoteReference.objects.bulk_create(VoteReference(question=question, dossier_number=r.number, documents_printed=r.documents, printed=r.printed,
                                                            source=r.source) for r in q.references)
        out["questions"] += len(vote.questions)
        out["questions_not_read"] += sum(1 for q in vote.questions if q.not_read)
        if vote.not_read:
            out["not_read"].append((vote.number, vote.not_read))
            continue
        if vote.status == "annulled":
            out["annulled"] += 1  # stated annulled by the report: no result and no ballot
            continue
        out["read"] += 1
        out["no_quorum"] += vote.status == "no-quorum"
        out["conflicts"] += bool(vote.conflicts)
        out["names_not_printed"] += bool(vote.names_not_printed)
        ballots = []
        for choice in CHOICES:
            for name in vote.names[choice]:
                if name not in members:
                    members[name] = Member.objects.get_or_create(jurisdiction=listing.jurisdiction, chamber=listing.chamber,
                                                                 legislature=listing.legislature, name_printed=name)[0]
                ballots.append(Ballot(roll_call=roll, member=members[name], choice=choice))
        Ballot.objects.bulk_create(ballots)
        out["ballots"] += len(ballots)
    listing.sitting, listing.reader_version, listing.read_status_printed = sitting, READER_VERSION, listing.status_printed
    listing.refused, listing.notes, listing.markers, listing.read_at = refused, out["notes"], found.markers if found else 0, timezone.now()
    listing.save()
    return out
