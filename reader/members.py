"""Pages about members of the Chamber, built only from what dossier pages print.

A member is identified by the key in the link the Chamber's page puts on the name. The Chamber puts that link only on
people who are a member when the page is read: an author printed without it (someone who has left the Chamber or has
become a minister, the government, a committee, the Senate) gets no page, and nothing here guesses that two printed
names are the same person. Names and parties are shown as printed. Every figure counts documents.
"""
from __future__ import annotations

from urllib.parse import quote

from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404
from django.shortcuts import render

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


def members(request):
    query = clean_query(request)
    everyone = signed().order_by().values("member_key").distinct().count()
    lines = DocumentAuthor.objects.count()
    listed = matching(query) if query else summaries(signed())
    return render(request, "reader/members.html", {"members": listed, "query": query, "total": everyone, "lines": lines,
                                                   "unlinked": lines - signed().count()})


def member(request, key: str):
    rows = signed().filter(member_key=key)
    found = summaries(rows)
    if not found:
        raise Http404("No document in this collection is printed with that member key.")
    (who,) = found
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
        "who": who, "parties": [{"party": p, "lines": who["party_lines"][p]} for p in who["parties"]], "kinds": kinds, "kind": kind,
        "kind_label": next(k["label"] for k in kinds if k["key"] == kind), "page": page, "entries": entries, "keep": f"kind={quote(kind)}",
        "profile": PROFILE_URL.format(key=quote(key, safe="")), "total": who["documents"],
    })
