"""Pages about members of the Chamber, built only from what dossier pages print.

A member is identified by the key in the link the Chamber's page puts on the name. The Chamber puts that link only on
people who are a member when the page is read: an author printed without it (someone who has left the Chamber or has
become a minister, the government, a committee, the Senate) gets no page, and nothing here guesses that two printed
names are the same person. Names and parties are shown as printed. Every figure counts documents.

Since the person lookup (app `people`) a member page also lists the amendments under which software read the person's
name as a signature, the ballots whose printed name software joined to the person, and the lines the Chamber's member
register prints about the person. Both are shown as what a
stored source prints and when it was read, never as a fact about the person today. A person the register lists and
no dossier page links (a member who became a minister, for example) has a page under the key `actr_<number>`.
"""
from __future__ import annotations

from urllib.parse import quote

from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import redirect, render

from people.models import NameUse, Person, PrintedName, RegisterLine, RosterName
from people.names import MATCHED, METHOD_VERSION, ORIGIN_WORDS
from proceedings.models import Ballot
from people.roster import rates, stored_counts
from sources.models import Document, DocumentAuthor

PER_PAGE = 50
QUERY_MAX = 100
# Checked on 24 December 2026 for a numeric key and one that starts with a letter: the page opens on that member.
# The dossier page prints the link relative ("showpage.cfm?..."); the folder is the one the Chamber's site serves it from.
PROFILE_URL = "https://www.dekamer.be/kvvcr/showpage.cfm?section=/depute&language=nl&cfm=cvview.cfm?key={key}"

# Kinds of document, decided by the Chamber's own type label; a report is a report even when it is the main document
# of its dossier. Each entry: key, label, and the condition on a document.
REPORT = Q(type_label__icontains="VERSLAG")
MAIN = Q(is_main=True) & ~REPORT
AMENDMENT = Q(is_main=False, type_label__istartswith="AMENDEMENT") & ~REPORT
KINDS = (
    ("main", "Bills and proposals", MAIN),
    ("amendments", "Amendment documents", AMENDMENT),
    ("reports", "Reports", REPORT),
    ("other", "Other documents", ~MAIN & ~AMENDMENT & ~REPORT),
)


def on_author(condition: Q) -> Q:
    """The same condition, read from an author line instead of from the document."""
    def move(node):
        if isinstance(node, Q):
            moved = Q(*[move(child) for child in node.children], _connector=node.connector, _negated=node.negated)
            return moved
        field, value = node
        return (f"document__{field}", value)
    return move(condition)


def display_name(name_raw: str) -> str:
    """The page prints 'Given, Family'; shown as 'Given Family'."""
    given, comma, family = name_raw.partition(",")
    return f"{given.strip()} {family.strip()}" if comma else name_raw.strip()


def family_name(name_raw: str) -> str:
    return name_raw.partition(",")[2].strip() or name_raw.strip()


def clean_query(request) -> str:
    return " ".join(request.GET.get("q", "").replace("\x00", " ").split())[:QUERY_MAX]  # PostgreSQL refuses a NUL in a text value


def signed():
    """Author lines with a key of the form the parser accepts (an older parser could store other text)."""
    return DocumentAuthor.objects.filter(member_key__regex=r"^[0-9A-Za-z_]{1,20}$")


def summaries(rows) -> list[dict]:
    """One entry per member key among the given author lines: the name most often printed, every party as printed
    (most often printed first), and how many documents the key is printed on."""
    members: dict[str, dict] = {}
    for key, name, party, n in rows.values_list("member_key", "name_raw", "party_raw").annotate(n=Count("id")).order_by("member_key", "name_raw", "party_raw"):
        m = members.setdefault(key, {"key": key, "names": {}, "parties": {}})
        m["names"][name] = m["names"].get(name, 0) + n
        if party:
            m["parties"][party] = m["parties"].get(party, 0) + n
    counts = {key: (documents, bills) for key, documents, bills in rows.values_list("member_key").annotate(
        documents=Count("document", distinct=True), bills=Count("document", filter=on_author(MAIN), distinct=True)).order_by()}
    out = []
    for key, m in members.items():
        name_raw = max(sorted(m["names"]), key=m["names"].get)
        out.append({"key": key, "name": display_name(name_raw), "sort": (family_name(name_raw).casefold(), name_raw.casefold(), key),
                    "other_names": [display_name(n) for n in sorted(m["names"]) if n != name_raw],
                    "parties": sorted(m["parties"], key=lambda p: (-m["parties"][p], p)), "party_lines": m["parties"],
                    "documents": counts[key][0], "bills": counts[key][1]})
    return sorted(out, key=lambda m: m["sort"])


def matching(query: str, limit: int | None = None) -> list[dict]:
    """Members every word of the query occurs in a printed name of."""
    rows = signed()
    for word in query.split():
        rows = rows.filter(name_raw__icontains=word)
    keys = rows.order_by("member_key").values_list("member_key", flat=True).distinct()
    # The summary is made from all lines of the members found, not only the lines whose printed name matched.
    return summaries(signed().filter(member_key__in=list(keys[:limit] if limit else keys)))


def others(query: str = "", limit: int | None = None) -> list[Person]:
    """Persons of the stored roster who are on no author line with a key, so not in the list of members, and have a page:
    all of them, or those every word of the query occurs in the name of."""
    rows = Person.objects.exclude(key__in=signed().values("member_key"))
    for word in query.split():
        rows = rows.filter(Q(family_name__icontains=word) | Q(given_name__icontains=word))
    return list(rows.order_by("family_name", "given_name", "key")[:limit])


def members(request):
    query = clean_query(request)
    everyone = signed().order_by().values("member_key").distinct().count()
    lines = DocumentAuthor.objects.count()
    listed = matching(query) if query else summaries(signed())
    return render(request, "reader/members.html", {"members": listed, "others": others(query), "query": query, "total": everyone, "lines": lines,
                                                   "unlinked": lines - signed().count(), "rates": rates(), "origin_words": ORIGIN_WORDS})


def last_printed(rows) -> dict:
    """{party text: (dossier code, day the stored copy of its page was made)} for the most recent stored copy that
    prints the text next to the name: where and when, so that no party text stands as a fact about today."""
    found: dict[str, tuple] = {}
    lines = rows.exclude(party_raw="").order_by("-document__snapshot__retrieved_at", "-document_id").values_list(
        "party_raw", "document__dossier__legislature", "document__dossier__chamber", "document__dossier__number", "document__snapshot__retrieved_at")
    for party, legislature, chamber, number, read_at in lines:
        found.setdefault(party, (f"{legislature}{chamber}{number}", read_at))
    return found


def person_parts(request, person: Person) -> dict:
    """What the person lookup adds to a member page: the signature lines and the ballots joined to the person, how
    complete that joining is in each legislature the person is on the roster of, and the lines of the member register.
    No figure is made from the ballots: they are listed, never counted per answer."""
    uses = (NameUse.objects.filter(place="signature", printed_name__person=person)
            .select_related("printed_name", "amendment__document__dossier")
            .order_by(F("amendment__document__filed_on").desc(nulls_last=True), "-amendment__document__code_raw", "amendment__number", "position"))
    signed_page = Paginator(uses, PER_PAGE).get_page(request.GET.get("signed"))
    # A ballot is linked through the name printed under the vote: the texts joined to this person that a vote prints.
    printed = [(legislature, text) for legislature, text, places in
               PrintedName.objects.filter(person=person, status=MATCHED).values_list("legislature", "printed", "uses") if places.get("ballot")]
    ballots = Ballot.objects.none()
    if printed:
        names = Q()
        for legislature, text in printed:
            names |= Q(member__legislature=legislature, member__name_printed=text)
        ballots = (Ballot.objects.filter(names, member__jurisdiction="BE", member__chamber="K").select_related("member", "roll_call__sitting")
                   .order_by("-roll_call__sitting__held_on", "-roll_call__sitting__number", "roll_call__number", "id"))
    ballot_page = Paginator(ballots, PER_PAGE).get_page(request.GET.get("ballots"))
    reading = []
    for legislature in RosterName.objects.filter(person=person).order_by("legislature").values_list("legislature", flat=True).distinct():
        counts = stored_counts(legislature)
        lines, voted = sum(counts["signature"].values()), sum(counts["ballot"].values())
        reading.append({"legislature": legislature, "lines": lines, "matched": counts["signature"][MATCHED], "open": lines - counts["signature"][MATCHED],
                        "ballots": voted, "ballots_matched": counts["ballot"][MATCHED], "ballots_open": voted - counts["ballot"][MATCHED]})
    register = list(RegisterLine.objects.filter(register_id=person.register_id).select_related("snapshot").order_by("legislature", "-kind", "begin", "role_id")
                    ) if person.register_id is not None else []
    return {"person": person, "signed_page": signed_page, "ballot_page": ballot_page, "reading": reading, "register": register,
            "register_read": max((line.snapshot.retrieved_at for line in register), default=None), "method": METHOD_VERSION, "origin_words": ORIGIN_WORDS}


def member(request, key: str):
    rows = signed().filter(member_key=key)
    found = summaries(rows)
    person = Person.objects.filter(key=key).first()
    if not found and person is None:
        # A person of the register gets the key of the dossier pages once a page prints one: the earlier address leads there.
        if key.startswith("actr_") and key[5:].isascii() and key[5:].isdigit():
            moved = Person.objects.filter(register_id=int(key[5:])).first()
            if moved is not None:
                return redirect("member", moved.key)
        raise Http404("No document in this collection is printed with that member key, and no stored roster holds that person.")
    who = found[0] if found else {"key": key, "name": person.name, "other_names": [], "parties": [], "party_lines": {}, "documents": 0, "bills": 0}
    seen = last_printed(rows) if who["parties"] else {}
    tally = rows.aggregate(**{name: Count("document", filter=on_author(q), distinct=True) for name, _, q in KINDS})
    kinds = [{"key": name, "label": label, "count": tally[name]} for name, label, _ in KINDS]
    kind = request.GET.get("kind", "")
    if kind not in tally:
        kind = next((k["key"] for k in kinds if k["count"]), "main")
    chosen = next(q for name, _, q in KINDS if name == kind)
    documents = (Document.objects.filter(pk__in=rows.order_by().values("document")).filter(chosen).select_related("dossier")
                 .order_by(F("filed_on").desc(nulls_last=True), "-dossier__legislature", "-code_raw", "id"))
    page = Paginator(documents, PER_PAGE).get_page(request.GET.get("page"))
    places: dict[int, list] = {}
    for line in rows.filter(document__in=[d.pk for d in page.object_list]).order_by("document_id", "position"):
        places.setdefault(line.document_id, []).append(line)  # the Chamber sometimes prints a member twice on one document
    entries = [{"doc": d, "places": [line.position + 1 for line in places[d.pk]],
                "roles": sorted({line.role_raw for line in places[d.pk] if line.role_raw and line.role_raw != "AUTEUR"})} for d in page.object_list]
    return render(request, "reader/member.html", {
        "who": who, "parties": [{"party": p, "lines": who["party_lines"][p], "dossier": seen[p][0], "read_at": seen[p][1]} for p in who["parties"]],
        "kinds": kinds, "kind": kind, **(person_parts(request, person) if person is not None else {}),
        "kind_label": next(k["label"] for k in kinds if k["key"] == kind), "page": page, "entries": entries, "keep": f"kind={quote(kind)}",
        "profile": PROFILE_URL.format(key=quote(key, safe="")) if found else "", "total": who["documents"],
    })
