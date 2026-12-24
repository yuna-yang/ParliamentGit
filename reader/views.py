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
        dossier.documents.select_related("snapshot").prefetch_related("authors"),
        key=lambda d: (d.filed_on is None, d.filed_on or date.max, d.body, d.number),
    )
    rows = [
        {"label": d.code_raw if d.body == dossier.chamber else f"Senate document {d.code_raw}", "doc": d,
         "href": d.pdf_url if is_safe_link(d.pdf_url) else "", "authors": list(d.authors.all())}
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
