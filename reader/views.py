import re
from datetime import date

from django.db import connection
from django.http import Http404, HttpResponse
from django.shortcuts import render

from sources.hosts import is_safe_link
from sources.models import Dossier

_CODE = re.compile(r"^(\d{1,3})([A-Z])(\d{1,5})$")


def get_dossier(code: str) -> Dossier:
    m = _CODE.match(code)
    if not m:
        raise Http404("Unknown dossier")
    try:
        return Dossier.objects.select_related("latest_snapshot", "last_run").get(
            legislature=int(m.group(1)), chamber=m.group(2), number=m.group(3).lstrip("0") or "0"
        )
    except Dossier.DoesNotExist:
        raise Http404("This dossier has not been imported.") from None


def healthz(request):
    """Liveness for the container healthcheck: the process answers and the database is reachable."""
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


def index(request):
    return render(request, "reader/index.html", {"dossiers": Dossier.objects.order_by("legislature", "number")})


def dossier_overview(request, code: str):
    dossier = get_dossier(code)
    docs = sorted(
        dossier.documents.select_related("snapshot", "text").prefetch_related("authors"),
        key=lambda d: (d.filed_on is None, d.filed_on or date.max, d.body, d.number),
    )
    rows = [
        {"label": d.code_raw if d.body == dossier.chamber else f"Senate document {d.code_raw}", "doc": d,
         "href": d.pdf_url if is_safe_link(d.pdf_url) else "", "has_text": hasattr(d, "text"), "authors": list(d.authors.all())}
        for d in docs
    ]
    milestones = [
        ("Submitted", dossier.submitted_on),
        ("Chamber vote (date as listed)", dossier.chamber_vote_on),
        ("Senate vote (date as listed)", dossier.senate_vote_on),
        ("Law dated", dossier.law_dated_on),
        ("Published in the Official Gazette", dossier.gazette_published_on),
    ]
    snap = dossier.latest_snapshot
    return render(request, "reader/dossier.html", {
        "dossier": dossier, "rows": rows, "milestones": [(k, v) for k, v in milestones if v],
        "stages": dossier.stage_events.all(), "snapshot": snap,
        "snapshot_href": snap.url if snap and is_safe_link(snap.url) else "",
    })


LANGUAGE_NAMES = {"fr": "French", "nl": "Dutch", "de": "German", "und": "language not determined"}


def get_document(dossier: Dossier, number: str):
    doc = dossier.documents.filter(body=dossier.chamber, number=number).select_related("snapshot").first()
    if doc is None:
        raise Http404("This dossier lists no such document.")
    return doc


def document_text(request, code: str, number: str):
    dossier = get_dossier(code)
    doc = get_document(dossier, number)
    text = getattr(doc, "text", None)
    pages = []
    if text is not None:
        current_page, current_band = None, None
        for block in text.blocks.all():
            if block.role != "body":
                continue
            if current_page is None or current_page["number"] != block.page:
                current_page = {"number": block.page, "bands": []}
                pages.append(current_page)
                current_band = None
            if current_band is None or current_band["band"] != block.band:
                current_band = {"band": block.band, "columns": [[] for _ in range(block.columns)], "n": block.columns}
                current_page["bands"].append(current_band)
            current_band["columns"][block.column].append(
                {"anchor": block.anchor, "language": block.language, "language_name": LANGUAGE_NAMES[block.language],
                 "lines": block.text.split("\n")})
    return render(request, "reader/document.html", {
        "dossier": dossier, "doc": doc, "text": text, "pages": pages,
        "pdf_href": doc.pdf_url if is_safe_link(doc.pdf_url) else "",
    })


def amendment_cards(dossier: Dossier) -> list[dict]:
    from legislation.models import Amendment
    from legislation.pdftext import flow

    cards = []
    for am in (Amendment.objects.filter(document__dossier=dossier)
               .select_related("document").prefetch_related("parts", "sponsors__listed_author")):
        sides = {}
        for lang in ("fr", "nl"):
            parts = [p for p in am.parts.all() if p.language == lang]
            sides[lang] = {role: [{"text": flow(p.text), "anchor": p.anchor} for p in parts if p.role == role]
                           for role in ("target", "instruction", "proposed", "justification")}
        cards.append({
            "am": am, "doc": am.document, "sides": [("fr", "French", sides["fr"]), ("nl", "Dutch", sides["nl"])],
            "sponsors": list(am.sponsors.all()),
            "withdrawn": " / ".join(x for x in (am.withdrawn_printed_fr, am.withdrawn_printed_nl) if x),
        })
    return cards


def amendments(request, code: str):
    dossier = get_dossier(code)
    sheets = [d for d in dossier.documents.filter(body=dossier.chamber).select_related("text")
              if d.type_label.upper().startswith("AMENDEMENT")]
    return render(request, "reader/amendments.html", {
        "dossier": dossier, "cards": amendment_cards(dossier),
        "unread": [d for d in sheets if not hasattr(d, "text")],
        "unparsed": [d for d in sheets if hasattr(d, "text") and not d.amendments.exists()],
        "sheets": sheets,
        "open_reviews": dossier.review_items.filter(status="open", kind__startswith="amendment").count(),
    })


CHOICE_WORDS = {"yes": "voted yes", "no": "voted no", "abstain": "abstained"}


def decision_cards(dossier: Dossier) -> list[dict]:
    from legislation.models import AmendmentSponsor
    from proceedings.models import Decision
    from proceedings.names import name_key

    sponsors = list(AmendmentSponsor.objects.filter(amendment__document__dossier=dossier, listed_author__isnull=False)
                    .select_related("amendment", "listed_author"))
    cards = []
    decisions = (Decision.objects.filter(dossier=dossier)
                 .select_related("sitting", "roll_call", "amendment__document").order_by("sitting__held_on", "sitting__number", "index"))
    for d in decisions:
        card = {"d": d, "sitting": d.sitting, "roll": d.roll_call, "tablers": [], "groups": [], "speakers": []}
        if d.roll_call is not None:
            ballots = list(d.roll_call.ballots.select_related("member"))
            by_key: dict = {}
            for b in ballots:
                by_key.setdefault(name_key(b.member.name_printed), []).append(b)
            seen = set()
            for s in sponsors:
                author = s.listed_author
                if author.pk in seen and not (d.amendment_id and s.amendment_id == d.amendment_id):
                    continue
                seen.add(author.pk)
                hits = by_key.get(name_key(author.name_raw), [])
                card["tablers"].append({
                    "author": author, "amendment": s.amendment, "of_this": bool(d.amendment_id and s.amendment_id == d.amendment_id),
                    "ballot": hits[0] if len(hits) == 1 else None, "matches": len(hits),
                    "words": CHOICE_WORDS[hits[0].choice] if len(hits) == 1 else "",
                })
            card["tablers"].sort(key=lambda t: (not t["of_this"], t["author"].name_raw))
            # one row per person per decision: a sponsor of several amendments is listed once, for the linked one first
            unique, out = set(), []
            for t in card["tablers"]:
                if t["author"].pk not in unique:
                    unique.add(t["author"].pk)
                    out.append(t)
            card["tablers"] = out
            for choice, label in (("yes", "Yes"), ("no", "No"), ("abstain", "Abstained")):
                names = sorted(b.member.name_printed for b in ballots if b.choice == choice)
                card["groups"].append({"label": label, "count": len(names), "names": names})
            item = d.sitting.passages.filter(index=d.index).values_list("item_number", flat=True).first()
            if item:
                idx = set(d.sitting.passages.filter(item_number=item).values_list("index", flat=True))
                card["speakers"] = [i for i in dossier.interventions.filter(sitting=d.sitting) if i.index in idx]
        cards.append(card)
    return cards


def votes(request, code: str):
    dossier = get_dossier(code)
    return render(request, "reader/votes.html", {
        "dossier": dossier, "cards": decision_cards(dossier),
        "open_reviews": dossier.review_items.filter(status="open", kind__in=["decision-link", "vote-totals", "vote-outcome"]).count(),
    })


def plenary_record(request, code: str, number: str):
    from proceedings.models import Sitting

    dossier = get_dossier(code)
    sitting = Sitting.objects.filter(jurisdiction=dossier.jurisdiction, chamber=dossier.chamber, legislature=dossier.legislature,
                                     number=int(number), decisions__dossier=dossier).select_related("snapshot").distinct().first()
    if sitting is None:
        raise Http404("No report of that sitting is stored for this dossier.")
    snap = sitting.snapshot
    return render(request, "reader/plenary.html", {
        "dossier": dossier, "sitting": sitting, "passages": sitting.passages.all(), "snapshot": snap,
        "report_href": snap.url if is_safe_link(snap.url) else "",
    })
