"""The roster of a legislature, and the join of every printed name to a person of it.

Three steps, each made from stored rows and repeatable:

1. `read_register` asks the Chamber's data service for the bodies of a legislature (the plenary assembly and each
   political group), stores every answer as a snapshot and keeps the dated lines about persons (RegisterLine).
2. `build_roster` makes the persons of the legislature from two sources: the register lines, and the author lines of
   the stored dossier pages that carry a member key. A person of the register and a member key are one person only
   when exactly one person on each side bears the same full name; the two numbers are never compared to join them, and
   a join the names no longer make is undone at the next run.
3. `match_names` joins every name the stored amendments of the legislature print (signature lines, names in headings)
   to a person of the roster by the rules of people.names, and stores the outcome for every printed text, matched or
   not, with the reason.

`match_printed_name(printed, legislature)` is the one function that answers for a single printed name: a signature
line, a name in a heading, and a name printed under a plenary vote ("Sample Bea", the order the annexes print).
The names of the votes are matched by the same run (place "ballot"); a ballot keeps its printed name and is linked to
the person through it, so no table of the votes is changed.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable

from django.db import transaction
from django.utils import timezone

from django.db.models import Count

from legislation.models import Amendment, AmendmentSponsor
from proceedings.models import Ballot
from sources import archive
from sources.fetch import FetchError, FetchPolicy, fetch
from sources.models import DocumentAuthor, SourceSnapshot

from . import register
from .models import REGISTER_KIND, NameUse, Person, PrintedName, RegisterLine, RosterName
from .names import METHOD_VERSION, STATUSES, Candidate, Outcome, letters, match, split_listed

MEMBER_KEY = re.compile(r"[0-9A-Za-z_]{1,20}", re.ASCII)  # the form member pages accept (reader.urls)
PLACES = ("signature", "heading", "ballot")
RIGHTS_NOTE = "Answer of the Chamber's data service, which says of its data that they are test data, not necessarily complete or up to date."


class RosterError(RuntimeError):
    """A step could not be carried out; nothing derived was changed. The message says why."""


# ---------------------------------------------------------------- reading the register

@dataclass
class RegisterReport:
    legislature: int
    requests: int = 0
    snapshots_created: int = 0
    snapshots_reused: int = 0
    bodies: list = field(default_factory=list)  # (label, lines)
    seats: int = 0
    groups: int = 0
    persons: int = 0
    not_read: list = field(default_factory=list)  # (body, role number, printed, reason)
    disclaimers: list = field(default_factory=list)
    read_at: object = None


def _obtain(url: str, policy: FetchPolicy, fetcher: Callable, report: RegisterReport) -> tuple[SourceSnapshot, bytes]:
    """One answer of the service, stored as a snapshot (the existing one when the same bytes are already stored)."""
    try:
        fetched = fetcher(url, policy)
    except FetchError as exc:
        raise RosterError(f"the register could not be read: {exc}") from exc
    report.requests += 1
    raw = fetched.body
    if not raw:
        raise RosterError(f"{url}: empty answer")
    digest = archive.sha256_hex(raw)
    held = SourceSnapshot.objects.filter(url=url, sha256=digest).first()
    if held is not None:
        report.snapshots_reused += 1
        return held, raw
    archive.store(raw)
    report.snapshots_created += 1
    return SourceSnapshot.objects.create(
        url=url, final_url=fetched.final_url, kind=REGISTER_KIND, sha256=digest, content_sha256=digest, retrieved_at=timezone.now(),
        content_type=fetched.content_type, encoding=fetched.charset or "utf-8", byte_length=len(raw), origin="live", rights_note=RIGHTS_NOTE), raw


def read_register(legislature: int, *, policy: FetchPolicy | None = None, max_requests: int = 30, fetcher: Callable | None = None) -> RegisterReport:
    """Ask the service for the bodies of the legislature and replace its stored lines by what it answers now.
    Every answer is kept as a snapshot. The lines are replaced only when every body was read; a failure leaves them."""
    policy = policy or FetchPolicy.from_settings()  # one policy for the run, so the pause between requests holds
    fetcher = fetcher or fetch  # the site's bounded fetcher; looked up here so that a test can stand in for the service
    report = RegisterReport(legislature=legislature)
    if max_requests < 3:
        raise RosterError("reading the register takes two lists and at least one body: allow at least 3 requests")
    try:
        _, raw = _obtain(register.groups_url(legislature), policy, fetcher, report)
        groups = register.group_bodies(register.parse_list(raw, "list of political groups"), legislature)
        _, raw = _obtain(register.plenary_url(legislature), policy, fetcher, report)
        plenary = register.plenary_body(register.parse_list(raw, "list of plenary bodies"), legislature)
        if report.requests + len(groups) + 1 > max_requests:
            raise RosterError(f"the register of legislature {legislature} takes {report.requests + len(groups) + 1} requests ({len(groups)} political groups, "
                              f"the plenary assembly, two lists) and {max_requests} are allowed; nothing was changed")
        read = []
        for kind, listed in [("seat", plenary)] + [("group", g) for g in groups]:
            snapshot, raw = _obtain(register.body_url(listed.id), policy, fetcher, report)
            body = register.parse_body(raw, f"body {listed.id}")
            if body.id != listed.id or body.path_nl != listed.path_nl:
                raise RosterError(f"body {listed.id} was asked for ({listed.path_nl}) and the answer is about {body.id} ({body.path_nl})")
            read.append((kind, body, snapshot))
    except register.RegisterError as exc:
        raise RosterError(f"the register is not in the layout this reader knows: {exc}") from exc
    rows, seen = [], set()
    for kind, body, snapshot in read:
        report.bodies.append((body.label_nl, len(body.lines)))
        report.not_read += [(body.label_nl, *entry) for entry in body.not_read]
        if body.disclaimer not in report.disclaimers:
            report.disclaimers.append(body.disclaimer)
        for line in body.lines:
            if line.role_id in seen:
                raise RosterError(f"line {line.role_id} of the register is printed under two bodies")
            seen.add(line.role_id)
            rows.append(RegisterLine(legislature=legislature, register_id=line.register_id, role_id=line.role_id, kind=kind, name_printed=line.name_printed,
                                     family_name=line.family_name, given_name=line.given_name, label_nl=body.label_nl, label_fr=body.label_fr,
                                     body_path=body.path_nl, function=line.function, begin=line.begin, end=line.end, status_printed=line.status, snapshot=snapshot))
    if not any(row.kind == "seat" for row in rows):
        raise RosterError(f"the plenary assembly of legislature {legislature} lists nobody; the stored lines were left as they are")
    with transaction.atomic():
        RegisterLine.objects.filter(legislature=legislature).delete()
        RegisterLine.objects.bulk_create(rows)
    report.seats = sum(1 for row in rows if row.kind == "seat")
    report.groups = len(rows) - report.seats
    report.persons = len({row.register_id for row in rows})
    report.read_at = timezone.now()
    return report


# ---------------------------------------------------------------- the persons of a legislature

@dataclass
class RosterReport:
    legislature: int
    persons: int = 0
    both: int = 0  # persons with a member key and a number of the register, joined by name
    key_only: int = 0
    register_only: int = 0
    numbers_equal: int = 0  # of the joined: the member key, read as a number, is the number of the register
    numbers_differ: int = 0
    not_joined: list = field(default_factory=list)  # why a key or a register number stayed alone although a name came near
    without_seat: list = field(default_factory=list)  # names the register lists in a group and not in the plenary assembly: not on the roster
    problems: list = field(default_factory=list)


def _full(family: str, given: str) -> str:
    return letters(given) + "|" + letters(family)


def build_roster(legislature: int) -> RosterReport:
    """Make the persons and the name forms of the legislature again from the stored register lines and author lines."""
    report = RosterReport(legislature=legislature)
    of_register: dict[int, dict] = defaultdict(dict)  # register number -> {(family, given): [lines, snapshot id, printed]}
    lines = RegisterLine.objects.filter(legislature=legislature)
    seated = set(lines.filter(kind="seat").values_list("register_id", flat=True))
    # A person the register lists in a political group and never in the plenary assembly has no seat to sign or vote
    # from: such a line is kept as read and makes no person (legislature 56: four lines under a group named "ZZZ").
    report.without_seat = sorted(set(lines.exclude(register_id__in=seated).values_list("name_printed", "label_nl")))
    for line in lines.filter(register_id__in=seated).order_by("snapshot__retrieved_at", "id"):
        entry = of_register[line.register_id].setdefault((line.family_name, line.given_name), [0, line.snapshot_id, line.name_printed])
        entry[0], entry[1] = entry[0] + 1, line.snapshot_id
    of_keys: dict[str, dict] = defaultdict(dict)  # member key -> {(family, given, printed): [lines, snapshot id]}
    authors = (DocumentAuthor.objects.exclude(member_key="").filter(document__dossier__legislature=legislature)
               .order_by("document__snapshot__retrieved_at", "id").values_list("member_key", "name_raw", "document__snapshot_id"))
    unreadable = Counter()
    for key, name_raw, snapshot_id in authors.iterator(chunk_size=5000):
        if not MEMBER_KEY.fullmatch(key):
            continue  # an older parser could store other text as a key; such a line has no member page either
        try:
            family, given = split_listed(name_raw)
        except ValueError:
            unreadable[(key, name_raw)] += 1
            continue
        entry = of_keys[key].setdefault((family, given, name_raw), [0, snapshot_id])
        entry[0], entry[1] = entry[0] + 1, snapshot_id
    for (key, name_raw), lines in sorted(unreadable.items()):
        report.problems.append(f"member key {key}: {lines} author line(s) print the name as {name_raw!r}, not as 'given name, family name'; not used as a name form")

    # A key and a register number are one person when their names are equal and nobody else's is, on either side.
    keys_of, numbers_of = defaultdict(set), defaultdict(set)
    by_name = defaultdict(set)
    for number, forms in of_register.items():
        for family, given in forms:
            by_name[_full(family, given)].add(number)
    for key, forms in of_keys.items():
        for family, given, _ in forms:
            for number in by_name.get(_full(family, given), ()):
                keys_of[number].add(key)
                numbers_of[key].add(number)
    pairs = {key: next(iter(numbers)) for key, numbers in numbers_of.items() if len(numbers) == 1 and len(keys_of[next(iter(numbers))]) == 1}
    for key, numbers in sorted(numbers_of.items()):
        if key not in pairs:
            report.not_joined.append(f"member key {key}: its printed name is that of {len(numbers)} person(s) of the register "
                                     f"({', '.join(map(str, sorted(numbers)))}), and of {max(len(keys_of[n]) for n in numbers)} member key(s); joined to none")

    def shown(forms: dict) -> tuple[str, str]:  # the form most lines print; the first in the alphabet among equals
        return min(forms, key=lambda form: (-forms[form][0], form))[:2]

    with transaction.atomic():
        # A join stands only while the names make it. A member key this legislature's pages print, held with a number
        # this legislature's register lists, loses the number when the names no longer pair the two (renamed, or now
        # borne by two); the number becomes a person of the register again below. A problem: the command ends with an
        # error once the names are matched, so that a person looks at it (the next run no longer sees it). A number this register does not list
        # says nothing here, and its join is left.
        for held in Person.objects.filter(member_key__in=list(of_keys), register_id__in=list(of_register)):
            if pairs.get(held.member_key) != held.register_id:
                report.problems.append(f"member key {held.member_key} was joined to number {held.register_id} of the register; the names printed now "
                                       f"do not make that join, so it was undone")
                held.register_id = None
                held.save(update_fields=["register_id"])
        persons: dict[tuple, Person] = {}
        for key in sorted(of_keys):
            number = pairs.get(key)
            mine, theirs = Person.objects.filter(member_key=key).first(), Person.objects.filter(register_id=number).first() if number else None
            if mine is not None and number and mine.register_id not in (None, number):
                # Only a number of another legislature's register can be held here: those of this one were undone above.
                report.problems.append(f"member key {key} was joined to number {mine.register_id} of the register and its name is now that of number {number}; left as it was")
                number, theirs = None, None
            if theirs is not None and theirs.member_key not in ("", key):
                report.problems.append(f"number {number} of the register was joined to member key {theirs.member_key} and its name is now that of key {key}; left as it was")
                number, theirs = None, None
            person = mine or theirs or Person(member_key=key)
            if mine is not None and theirs is not None and mine.pk != theirs.pk:
                theirs.delete()  # the two rows are one person: the row of the member key stays, its address is in use
            family, given = shown(of_register[number]) if number else shown(of_keys[key])
            person.key, person.member_key, person.family_name, person.given_name = key, key, family, given
            if number:
                person.register_id = number
            person.save()
            persons[("key", key)] = person
            if number:
                persons[("number", number)] = person
        for number in sorted(of_register):
            if ("number", number) in persons:
                continue
            person = Person.objects.filter(register_id=number).first() or Person(register_id=number, key=f"actr_{number}")
            person.family_name, person.given_name = shown(of_register[number])
            person.save()
            persons[("number", number)] = person
        RosterName.objects.filter(legislature=legislature).delete()
        names = []
        for number, forms in of_register.items():
            names += [RosterName(person=persons[("number", number)], legislature=legislature, source="register", printed=printed, family_name=family,
                                 given_name=given, lines=lines, snapshot_id=snapshot_id) for (family, given), (lines, snapshot_id, printed) in forms.items()]
        for key, forms in of_keys.items():
            names += [RosterName(person=persons[("key", key)], legislature=legislature, source="dossier-page", printed=printed, family_name=family,
                                 given_name=given, lines=lines, snapshot_id=snapshot_id) for (family, given, printed), (lines, snapshot_id) in forms.items()]
        RosterName.objects.bulk_create(names)
        Person.objects.filter(names__isnull=True).delete()  # a person no legislature's sources print any more
    people = {p.pk: p for p in persons.values()}
    report.persons = len(people)
    for person in people.values():
        if person.member_key and person.register_id:
            report.both += 1
            same = person.member_key.isascii() and person.member_key.isdigit() and int(person.member_key) == person.register_id
            report.numbers_equal += same
            report.numbers_differ += not same
        elif person.member_key:
            report.key_only += 1
        else:
            report.register_only += 1
    return report


def groups_on(person: Person, legislature: int, day) -> list:
    """The lines of the register that place the person in a political group on a day: begun on or before it and not
    ended before it (the service prints one day as the end of one line and the begin of the next, so a day of change
    gives two lines). What the register prints, read on the day of each line's snapshot; empty when it prints nothing."""
    if person.register_id is None:
        return []
    lines = RegisterLine.objects.filter(legislature=legislature, kind="group", register_id=person.register_id, begin__lte=day).select_related("snapshot")
    return [line for line in lines.order_by("begin", "role_id") if line.end is None or line.end >= day]


def roster_of(legislature: int) -> tuple:
    """The persons of a legislature as candidates for a printed name: every name form the sources print for each."""
    forms = defaultdict(set)
    for key, family, given in RosterName.objects.filter(legislature=legislature).values_list("person__key", "family_name", "given_name"):
        forms[key].add((family, given))
    return tuple(Candidate(key, tuple(sorted(found))) for key, found in sorted(forms.items()))


def match_printed_name(printed: str, legislature: int, roster: tuple | None = None) -> Outcome:
    """Which person of the legislature a printed name is: a signature line, a name in a heading, a name of a vote annex.
    Matched only when exactly one person of the stored roster fits (people.names). Pass `roster` (from roster_of) when
    asking for many names."""
    return match(printed, roster_of(legislature) if roster is None else roster, legislature)


def name_digest(printed: str) -> str:
    return hashlib.sha256(printed.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- every printed name of the stored amendments

@dataclass
class MatchReport:
    legislature: int
    roster: int = 0
    forms: dict = field(default_factory=dict)  # place -> Counter(status -> distinct printed texts)
    uses: dict = field(default_factory=dict)  # place -> Counter(status -> times printed)
    how: Counter = field(default_factory=Counter)  # of the matched texts: which fit
    distinct: int = 0
    removed: int = 0
    amendments: int = 0
    ballots: int = 0


def printed_names(legislature: int) -> list[tuple]:
    """(amendment id, place, position, printed text) for every name the stored amendments of the legislature print."""
    found = []
    for pk, signatures in Amendment.objects.filter(document__dossier__legislature=legislature).values_list("pk", "signatures").iterator(chunk_size=2000):
        found += [(pk, "signature", position, line["text"]) for position, line in enumerate(signatures)]
    found += [(pk, "heading", position, name) for pk, position, name in
              AmendmentSponsor.objects.filter(amendment__document__dossier__legislature=legislature).values_list("amendment_id", "position", "name_printed")]
    return found


def ballot_names(legislature: int) -> dict[str, int]:
    """{name as printed under a vote: ballots stored with it} for the votes of the legislature."""
    rows = (Ballot.objects.filter(member__jurisdiction="BE", member__chamber="K", member__legislature=legislature)
            .values_list("member__name_printed").annotate(n=Count("id")).order_by())
    return dict(rows)


def match_names(legislature: int) -> MatchReport:
    """Store the outcome for every printed name of the legislature, and where each is printed: under and in the
    headings of the stored amendments, and under the stored votes. Texts printed nowhere any more are removed. One
    transaction: a reader never sees half of it."""
    roster = roster_of(legislature)
    report = MatchReport(legislature=legislature, roster=len(roster), forms={p: Counter() for p in PLACES}, uses={p: Counter() for p in PLACES})
    found = printed_names(legislature)
    report.amendments = len({pk for pk, _, _, _ in found})
    uses: dict[str, Counter] = defaultdict(Counter)
    for _, place, _, text in found:
        uses[text][place] += 1
    ballots = ballot_names(legislature)
    report.ballots = sum(ballots.values())
    for text, times in ballots.items():
        uses[text]["ballot"] += times
    people = {p.key: p for p in Person.objects.filter(key__in=[c.key for c in roster])}
    names = {c.key: c.display for c in roster}
    now = timezone.now()
    with transaction.atomic():
        rows = {}
        for text in sorted(uses):
            outcome = match_printed_name(text, legislature, roster)
            rows[text], _ = PrintedName.objects.update_or_create(legislature=legislature, digest=name_digest(text), defaults=dict(
                printed=text, status=outcome.status, person=people[outcome.person] if outcome.person else None, how=outcome.how, reason=outcome.reason,
                candidates=[{"key": key, "name": names[key]} for key in outcome.candidates], name=outcome.name, label_printed=outcome.label_printed[:120],
                uses=dict(uses[text]), method_version=outcome.method, computed_at=now))
            for place, times in uses[text].items():
                report.forms[place][outcome.status] += 1
                report.uses[place][outcome.status] += times
            if outcome.how:
                report.how[outcome.how] += 1
        report.removed = PrintedName.objects.filter(legislature=legislature).exclude(pk__in=[row.pk for row in rows.values()]).delete()[0]
        NameUse.objects.filter(amendment__document__dossier__legislature=legislature).delete()
        NameUse.objects.bulk_create([NameUse(printed_name=rows[text], amendment_id=pk, place=place, position=position) for pk, place, position, text in found],
                                    batch_size=2000)
    report.distinct = len(uses)
    return report


def stored_counts(legislature: int) -> dict:
    """What is stored for a legislature, for the pages and the command: per place, how many printed names (times
    printed) have each status. From the rows, never from memory."""
    out = {place: {status: 0 for status, _ in STATUSES} for place in PLACES}
    for uses, status in PrintedName.objects.filter(legislature=legislature).values_list("uses", "status"):
        for place, times in uses.items():
            out[place][status] += times
    return out


def rates() -> list[dict]:
    """Per legislature with stored outcomes, per place and status: distinct printed texts and times printed. What the
    members page publishes about the matching; from the rows, never from memory."""
    found: dict = {}
    for legislature, status, uses, version in PrintedName.objects.values_list("legislature", "status", "uses", "method_version").order_by("legislature"):
        entry = found.setdefault(legislature, {"legislature": legislature, "versions": set(), "places": {p: {s: [0, 0] for s, _ in STATUSES} for p in PLACES}})
        entry["versions"].add(version)
        for place, times in uses.items():
            entry["places"][place][status][0] += 1
            entry["places"][place][status][1] += times
    out = []
    for entry in found.values():
        places = []
        for place in PLACES:
            cells = entry["places"][place]
            times = sum(t for _, t in cells.values())
            places.append({"place": place, "distinct": sum(d for d, _ in cells.values()), "times": times,
                           "statuses": [{"status": s, "distinct": cells[s][0], "times": cells[s][1], "share": cells[s][1] * 100 / times if times else None} for s, _ in STATUSES]})
        out.append({"legislature": entry["legislature"], "versions": sorted(entry["versions"]), "places": places})
    return out


def lookup(legislature: int, texts) -> dict:
    """{printed text: PrintedName} for the given texts of one legislature (those for which an outcome is stored)."""
    digests = {name_digest(text): text for text in texts}
    return {digests[row.digest]: row for row in PrintedName.objects.filter(legislature=legislature, digest__in=list(digests)).select_related("person")}
