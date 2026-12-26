"""Plenary sittings and the votes read from their reports in bulk: the list of sittings of a legislature, the page of
one sitting, the cards the Votes page of a dossier shows, and the coverage figures.

Everything shown is what a report prints: the question, the agenda heading, the result, the counts and the names. A
vote is tied to a dossier only by a document number the report prints for it; the page shows that printed reference.
No name is joined to a political group, and nothing is counted per person or per group. A name under a vote links to
a person's page only where `match_names` joined the printed text to exactly one person (people.roster), and is shown
with that origin.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from crosscheck.about import SITTING_ABOUT
from crosscheck.models import CONFLICT, UNANSWERED, SittingCheck
from crosscheck.sittings import REASONS
from proceedings.models import Ballot, ListedSitting, RollCall, Sitting, VoteQuestion, VoteReference
from sources.hosts import is_safe_link
from sources.models import Dossier

from .checks import VERDICT_WORDS, printed_values, reason_of

ANSWERS = (("yes", "Yes"), ("no", "No"), ("abstain", "Abstained"))
KIND_WORDS = {"amendment": "an amendment", "article": "an article", "point": "a point of a text", "whole": "a text as a whole", "motion": "a motion",
              "": "kind not stated"}
# A vote read: not refused by the reader, and not stated annulled (a vote without quorum is read: it settled nothing).
TAKEN = Q(not_read="") & ~Q(status="annulled")
SOURCE_WORDS = {"question": "printed in the question", "heading": "printed in the agenda heading; no question is printed for this vote"}


def report_href(sitting: Sitting, anchor: str = "") -> str:
    """The official report, at the agenda heading when the file names one. Empty when the stored address is not one
    of the official hosts."""
    url = sitting.snapshot.url
    if not is_safe_link(url):
        return ""
    return f"{url}#{anchor}" if anchor else url


def names_by_roll(roll_ids) -> dict:
    """{roll call id: [{label, count, names}]} for the roll calls named; each name is {text, match}, where match is
    what `match_names` stored for the printed text (people.models.PrintedName) or None. One query for the ballots
    and one per legislature for the stored outcomes."""
    from people.roster import lookup

    found: dict = defaultdict(lambda: defaultdict(list))
    rows = (Ballot.objects.filter(roll_call__in=roll_ids).values_list("roll_call_id", "choice", "member__name_printed", "member__legislature")
            .order_by("member__name_printed"))
    texts: dict = defaultdict(set)
    for roll, choice, name, legislature in rows:
        found[roll][choice].append((name, legislature))
        texts[legislature].add(name)
    stored = {legislature: lookup(legislature, names) for legislature, names in texts.items()}
    return {roll: [{"label": label, "count": len(by[key]), "names": [{"text": name, "match": stored[legislature].get(name)} for name, legislature in by[key]],
                    "matched": any(stored[legislature].get(name) for name, legislature in by[key])}
                   for key, label in ANSWERS] for roll, by in found.items()}


def stored_dossiers(legislature: int, numbers) -> dict:
    """{printed number: dossier} for the numbers that are stored Chamber dossiers of the legislature."""
    rows = Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number__in=set(numbers))
    return {d.number: d for d in rows}


def question_cards(questions: list, legislature: int) -> list[dict]:
    """One card per question, in the order given. The names of a vote are put on the first card of that vote only."""
    groups = names_by_roll({q.roll_call_id for q in questions})
    known = stored_dossiers(legislature, {r.dossier_number for q in questions for r in q.references.all()})
    cards, shown = [], {}
    for q in questions:
        roll, sitting = q.roll_call, q.roll_call.sitting
        first = shown.setdefault(roll.pk, f"s{sitting.number}-p{q.index}")
        cards.append({
            "q": q, "roll": roll, "sitting": sitting, "id": f"s{sitting.number}-p{q.index}", "kind_words": KIND_WORDS[q.kind],
            "heading": q.heading, "report_href": report_href(sitting, q.anchor),
            "references": [{"ref": r, "dossier": known.get(r.dossier_number), "source_words": SOURCE_WORDS[r.source]} for r in q.references.all()],
            "groups": groups.get(roll.pk, []) if first == f"s{sitting.number}-p{q.index}" else [], "names_at": first,
        })
    return cards


def dossier_questions(dossier: Dossier):
    """The questions put to a vote read in bulk for which the report prints this dossier's number."""
    printed = VoteReference.objects.filter(dossier_number=dossier.number).values("question_id")
    return (VoteQuestion.objects.filter(
        pk__in=printed, roll_call__origin="software", roll_call__sitting__jurisdiction=dossier.jurisdiction,
        roll_call__sitting__chamber=dossier.chamber, roll_call__sitting__legislature=dossier.legislature)
        .select_related("roll_call__sitting__snapshot").prefetch_related("references")
        .order_by("roll_call__sitting__held_on", "roll_call__sitting__number", "index"))


def dossier_vote_cards(dossier: Dossier) -> dict:
    """What the Votes page of a dossier shows of the votes read in bulk: {cards, not_read, reader_versions}."""
    cards = question_cards(list(dossier_questions(dossier)), dossier.legislature)
    read = [c for c in cards if not c["roll"].not_read]
    listed = ListedSitting.objects.filter(jurisdiction=dossier.jurisdiction, chamber=dossier.chamber, legislature=dossier.legislature)
    return {"cards": read, "not_read": [c for c in cards if c["roll"].not_read], "reader_versions": sorted({c["roll"].reader_version for c in cards}),
            "rolls": len({c["roll"].pk for c in read}), "sittings_listed": listed.count(),
            "sittings_read": listed.exclude(reader_version="").filter(refused="").count()}


def vote_days(dossier: Dossier) -> list:
    """The dates of the sittings at which a vote read in bulk prints this dossier's number. (The decisions of a case
    file are shown in the change inspector, linked by an editor.)"""
    return sorted(set(dossier_questions(dossier).values_list("roll_call__sitting__held_on", flat=True)))


# ---------------------------------------------------------------- coverage


def vote_figures(legislature: int) -> list[dict]:
    """Coverage of the plenary votes of a legislature, from the database: [{key, text, value}], in the form of
    reader.changes.coverage. The overview page and the `coverage` command print it after that list."""
    listed = ListedSitting.objects.filter(legislature=legislature)
    rolls = RollCall.objects.filter(sitting__legislature=legislature)
    bulk = rolls.filter(origin="software")
    taken = bulk.filter(TAKEN)
    questions = VoteQuestion.objects.filter(roll_call__sitting__legislature=legislature, roll_call__origin="software")
    printed: dict = defaultdict(set)
    for question, number in VoteReference.objects.filter(question__in=questions).values_list("question_id", "dossier_number"):
        printed[question].add(number)
    stored = set(Dossier.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature).values_list("number", flat=True))
    links = Counter(min(2, len(numbers & stored)) for numbers in printed.values())
    n_questions = questions.count()
    dossiers = {number for numbers in printed.values() for number in numbers & stored}
    figures = [
        ("sittings_listed", "Plenary sittings in the Chamber's list of integral reports, as last read", listed.count()),
        ("sittings_read", "Plenary sittings whose report was read for votes by software (the others wait for import_votes, are not published yet, or were refused)",
         listed.exclude(reader_version="").filter(refused="").count()),
        ("sittings_refused", "Reports that were stored and not taken for the report of their sitting (the reason is on the sitting's page)",
         listed.exclude(refused="").count()),
        ("votes_read", "Votes read from those reports by software and not checked by an editor: their counts as printed, and their names where the report "
         "prints them and they add up to the counts printed with them", taken.count()),
        ("votes_counts", "Of those, electronic counts (supporters counted; the report prints no names)", taken.filter(form="count").count()),
        ("votes_no_quorum", "Of those, votes after which the report states that the quorum was not reached: they settled nothing", taken.filter(status="no-quorum").count()),
        ("votes_conflicts", "Of those, votes for which the report prints a value twice, differently (the sources differ): both values are shown, nothing is corrected",
         taken.exclude(conflicts=[]).count()),
        ("votes_names_not_printed", "Of those, votes whose counts the report prints without names (no annex, technical reasons, the file ends): no ballot is stored",
         taken.exclude(names_not_printed="").count()),
        ("votes_annulled", "Votes the reports state annulled: stored with no result and no ballot", bulk.filter(not_read="", status="annulled").count()),
        ("questions_not_read", "Questions put to those votes of which a part is not read (which earlier result was applied, which document), each with its reason",
         questions.exclude(not_read="").count()),
        ("votes_not_read", "Votes found in those reports and not read, each with its reason on the sitting's page (no ballot is stored for them)",
         bulk.exclude(not_read="").count()),
        ("ballots", "Ballots of the votes read by software: one per name printed under an answer",
         Ballot.objects.filter(roll_call__in=bulk).count()),
        ("vote_questions", "Questions put to the votes found in those reports, read or not (the house can apply the result of one vote to further questions)",
         n_questions),
        ("questions_one_dossier", "Questions for which the report prints the number of exactly one stored dossier", links[1]),
        ("questions_several", "Questions for which the report prints the numbers of more than one stored dossier", links[2]),
        ("questions_unknown", "Questions whose printed document number is not that of a stored dossier", links[0]),
        ("questions_no_number", "Questions for which the report prints no document number (motions, requests for advice, the agenda)", n_questions - len(printed)),
        ("dossiers_with_votes", "Dossiers for which at least one vote read by software prints their number", len(dossiers)),
        ("votes_editor", "Roll calls read for case files, where an editor follows up", rolls.filter(origin="editor").count()),
    ]
    return [{"key": key, "text": text, "value": value} for key, text, value in figures]


# ---------------------------------------------------------------- pages


def _state(listing: ListedSitting | None, sitting: Sitting | None, counts: dict) -> dict:
    """In words what this site holds of one sitting."""
    if sitting is not None and not (listing is not None and listing.reader_version and listing.sitting_id == sitting.pk):
        return {"key": "case-file", "words": "read for a case file: only the votes of that dossier are stored"}
    if listing is None or not listing.reader_version:
        if listing is not None and listing.status_printed.lower().startswith("nog niet beschikbaar"):
            return {"key": "not-available", "words": "the Chamber has not published the report yet"}
        return {"key": "waiting", "words": "not read yet (waits for import_votes)"}
    if listing.refused:
        return {"key": "refused", "words": "the file stored was not taken for the report of this sitting"}
    read, unread = counts.get("read", 0), counts.get("not_read", 0)
    if not read and not unread and not counts.get("annulled"):
        return {"key": "read", "words": "read: the report numbers no vote"}
    annulled = counts.get("annulled", 0)
    return {"key": "read", "words": f"read: {read} vote{'s' if read != 1 else ''} read" + (f", {annulled} annulled" if annulled else "")
            + (f", {unread} not read" if unread else "")}


@require_GET
def sittings(request, legislature: str):
    legislature = int(legislature)
    listed = {row.number: row for row in ListedSitting.objects.filter(legislature=legislature).select_related("listed_in")}
    stored = {s.number: s for s in Sitting.objects.filter(legislature=legislature)}
    if not listed and not stored:
        raise Http404("No plenary sitting of that legislature is stored.")
    counts: dict = defaultdict(dict)
    per = (RollCall.objects.filter(sitting__legislature=legislature).values("sitting_id")
           .annotate(annulled=Count("id", filter=Q(not_read="", status="annulled")), read=Count("id", filter=TAKEN),
                     not_read=Count("id", filter=~Q(not_read=""))))  # not_read last: an annotation of that name hides the field
    for row in per:
        counts[row["sitting_id"]] = row
    rows = []
    for number in sorted(set(listed) | set(stored), reverse=True):
        listing, sitting = listed.get(number), stored.get(number)
        url = listing.report_url if listing else sitting.snapshot.url
        rows.append({"number": number, "listing": listing, "sitting": sitting, "held_on": listing.held_on if listing else sitting.held_on,
                     "state": _state(listing, sitting, counts.get(sitting.pk, {}) if sitting else {}),
                     "report_href": url if is_safe_link(url) else ""})
    found = Counter(row["state"]["key"] for row in rows)
    states = {key.replace("-", "_"): found[key] for key in ("read", "waiting", "refused", "not-available", "case-file")}
    list_copy = max((row.listed_in.retrieved_at for row in listed.values()), default=None)
    return render(request, "reader/sittings.html", {
        "legislature": legislature, "rows": rows, "states": states, "list_copy": list_copy, "listed": len(listed),
        "has_dossiers": Dossier.objects.filter(legislature=legislature).exists(),
        "figures": [f for f in vote_figures(legislature) if f["key"] in ("votes_read", "votes_not_read", "ballots", "vote_questions")],
    })


@require_GET
def sitting(request, legislature: str, number: str):
    legislature, number = int(legislature), int(number)
    stored = Sitting.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=number).select_related("snapshot").first()
    listing = ListedSitting.objects.filter(jurisdiction="BE", chamber="K", legislature=legislature, number=number).first()
    if stored is None and listing is None:
        raise Http404("No plenary sitting of that number is stored or listed.")
    found = stored.roll_calls.aggregate(annulled=Count("id", filter=Q(not_read="", status="annulled")), read=Count("id", filter=TAKEN),
                                        not_read=Count("id", filter=~Q(not_read=""))) if stored else {}
    ctx = {"legislature": legislature, "number": number, "sitting": stored, "listing": listing, "state": _state(listing, stored, found),
           "held_on": listing.held_on if listing else stored.held_on, "has_dossiers": Dossier.objects.filter(legislature=legislature).exists(),
           "report_href": (report_href(stored) if stored else listing.report_url if is_safe_link(listing.report_url) else "")}
    if stored is None:
        return render(request, "reader/sitting.html", ctx)
    rolls = list(stored.roll_calls.order_by("number"))
    if ctx["state"]["key"] == "case-file":
        ctx["case_rolls"] = [{"roll": roll, "dossiers": sorted({d.dossier.code for d in roll.decisions.select_related("dossier")})} for roll in rolls]
        return render(request, "reader/sitting.html", ctx)
    questions = list(VoteQuestion.objects.filter(roll_call__sitting=stored).select_related("roll_call__sitting__snapshot").prefetch_related("references")
                     .order_by("roll_call__number", "index"))
    by_roll: dict = defaultdict(list)
    for card in question_cards(questions, legislature):
        by_roll[card["roll"].pk].append(card)
    groups = names_by_roll([roll.pk for roll in rolls])
    votes = [{"roll": roll, "cards": by_roll.get(roll.pk, []), "groups": groups.get(roll.pk, [])} for roll in rolls]
    checks = []
    for check in SittingCheck.objects.filter(sitting=stored).order_by("kind"):
        checks.append({"check": check, "title": check.get_kind_display(), "words": VERDICT_WORDS[check.verdict], "about": SITTING_ABOUT[check.kind],
                       "answered": sum(1 for m in check.methods if m["answer"] is not None),
                       "printed": printed_values(check.detail) if check.verdict == CONFLICT else [],
                       "reason": reason_of(check.detail, REASONS[check.kind]) if check.verdict == UNANSWERED else None})
    ctx.update({
        "votes": [v for v in votes if not v["roll"].not_read and v["roll"].status != "annulled"], "not_read": [v for v in votes if v["roll"].not_read],
        "annulled": [v for v in votes if v["roll"].status == "annulled" and not v["roll"].not_read], "checks": checks,
        "reader_version": listing.reader_version, "questions": sum(1 for q in questions if not q.roll_call.not_read),
    })
    return render(request, "reader/sitting.html", ctx)
