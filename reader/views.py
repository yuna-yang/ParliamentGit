import re
from datetime import date

from django.http import Http404
from django.shortcuts import render

from sources.hosts import is_safe_link
from sources.models import Dossier

_CODE = re.compile(r"^(\d{1,3})([A-Z])(\d{1,5})$")


def dossier_overview(request, code: str):
    m = _CODE.match(code)
    if not m:
        raise Http404("Unknown dossier")
    try:
        dossier = Dossier.objects.select_related("latest_snapshot").get(
            legislature=int(m.group(1)), chamber=m.group(2), number=m.group(3).lstrip("0") or "0"
        )
    except Dossier.DoesNotExist:
        raise Http404("This dossier has not been imported.") from None

    docs = sorted(
        dossier.documents.select_related("snapshot").prefetch_related("authors"),
        key=lambda d: (d.filed_on is None, d.filed_on or date.max, d.body, d.number),
    )
    rows = [
        {
            "label": (
                f"{dossier.legislature}{dossier.chamber}{dossier.number.zfill(4)}{d.number}"
                if d.body == "K"
                else f"Senate document {d.number}"
            ),
            "doc": d,
            "href": d.pdf_url if is_safe_link(d.pdf_url) else "",
            "authors": list(d.authors.all()),
        }
        for d in docs
    ]
    milestones = [
        ("Submitted", dossier.submitted_on),
        ("Chamber vote (date only, see vote record later)", dossier.chamber_vote_on),
        ("Senate vote (date only)", dossier.senate_vote_on),
        ("Law dated", dossier.law_dated_on),
        ("Published in the Official Gazette", dossier.gazette_published_on),
    ]
    snap = dossier.latest_snapshot
    return render(
        request,
        "reader/dossier.html",
        {
            "dossier": dossier,
            "rows": rows,
            "milestones": [(k, v) for k, v in milestones if v],
            "snapshot": snap,
            "snapshot_href": snap.url if snap and is_safe_link(snap.url) else "",
        },
    )
