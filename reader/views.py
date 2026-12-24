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
