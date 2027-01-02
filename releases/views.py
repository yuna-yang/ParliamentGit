import copy

from django.conf import settings
from django.http import Http404, HttpResponseNotModified, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import parse_etags
from django.views.decorators.http import require_GET

from reader.views import change_response, compare_response, get_dossier, is_safe_link, statements
from sources.models import Dossier

from .export import FORMAT, change_summary, cross_checks, export_dossier
from .models import Release

JSON = {"ensure_ascii": False, "indent": 1}


def _json(data, **headers) -> JsonResponse:
    response = JsonResponse(data, json_dumps_params=JSON)
    response["Access-Control-Allow-Origin"] = "*"  # public, read-only, no credentials
    for key, value in headers.items():
        response[key.replace("_", "-")] = value
    return response


def _meta(r: Release) -> dict:
    return {"number": r.number, "dossier": r.dossier_code, "published_at": r.created_at.isoformat(), "note": r.note, "sha256": r.sha256,
            "open_review_items": r.open_review_items, "page": f"/r/{r.number}/d/{r.dossier_code}/", "json": f"/api/v1/releases/{r.number}/"}


def _release(number) -> Release:
    try:
        return Release.objects.get(number=int(number))
    except (Release.DoesNotExist, ValueError):
        raise Http404("No such release.") from None


@require_GET
def api_index(request):
    return _json({
        "format": FORMAT,
        "about": "Read-only. A release never changes and is the form to cite; a working copy is the current state and may change.",
        "endpoints": {"dossiers": "/api/v1/dossiers/", "dossier working copy": "/api/v1/dossiers/<code>/",
                      "releases": "/api/v1/releases/", "release": "/api/v1/releases/<number>/",
                      # Lists with page and page_size (see releases.lists and docs/API.md).
                      "dossiers of a legislature, paged": "/api/v1/legislatures/<number>/dossiers/",
                      "documents of a dossier, paged": "/api/v1/dossiers/<code>/documents/",
                      "text versions of a dossier, paged": "/api/v1/dossiers/<code>/text-versions/",
                      "amendments of a dossier as read from its amendment sheets, paged": "/api/v1/dossiers/<code>/amendments/",
                      "roll calls of a dossier an editor prepared, with ballots, paged (for every other dossier see the votes that print its number)": "/api/v1/dossiers/<code>/roll-calls/",
                      "members of a legislature as printed, paged": "/api/v1/legislatures/<number>/members/",
                      # Votes read in bulk from the plenary reports (work item 25).
                      "votes of a legislature read from the plenary reports, paged": "/api/v1/legislatures/<number>/votes/",
                      "ballots of one vote, paged": "/api/v1/legislatures/<number>/votes/<sitting>/<vote>/ballots/",
                      "votes that print a dossier's number, paged": "/api/v1/dossiers/<code>/votes/",
                      # Read from the documents of a dossier (work item 28), offered when the discussion is shown (settings.DISCUSSION_SHOWN).
                      **({"passages printed under an article heading in a dossier's documents, paged": "/api/v1/dossiers/<code>/passages/",
                          "sentences of a dossier's committee reports that print a vote, paged": "/api/v1/dossiers/<code>/committee-votes/"}
                         if settings.DISCUSSION_SHOWN else {})},
    })


@require_GET
def api_dossiers(request):
    latest = {}
    for r in Release.objects.order_by("number"):
        latest[r.dossier_code] = r.number
    return _json({"dossiers": [{"code": d.code, "title": d.title, "working_copy": f"/api/v1/dossiers/{d.code}/", "latest_release": latest.get(d.code)}
                               for d in sorted(Dossier.objects.all(), key=lambda d: d.code)]})


@require_GET
def api_dossier(request, code: str):
    dossier = get_dossier(code)
    return _json({"state": "working copy: the current state, which may change; cite a release instead",
                  "releases": [_meta(r) for r in Release.objects.filter(dossier_code=dossier.code)], **export_dossier(dossier),
                  # derived by a command and remade at any time: in the working copy only, never in a release
                  "change_summary": change_summary(dossier), "cross_checks": cross_checks(dossier)},
                 Cache_Control="no-cache")


@require_GET
def api_releases(request):
    return _json({"releases": [_meta(r) for r in Release.objects.all()]})


@require_GET
def api_release(request, number: str):
    r = _release(number)
    etag = f'"{r.sha256}"'
    headers = {"ETag": etag, "Cache-Control": "public, max-age=31536000, immutable", "Access-Control-Allow-Origin": "*"}
    asked = parse_etags(request.headers.get("If-None-Match", ""))
    if "*" in asked or etag in [tag.removeprefix("W/") for tag in asked]:
        return HttpResponseNotModified(headers=headers)
    return _json({"release": _meta(r), **r.payload}, ETag=etag, Cache_Control=headers["Cache-Control"])


@require_GET
def release_redirect(request, number: str):
    r = _release(number)
    return redirect("release", number=r.number, code=r.dossier_code)


@require_GET
def release_page(request, number: str, code: str):
    r = _release(number)
    if r.dossier_code != code:
        raise Http404("That release is of another dossier.")
    p = copy.deepcopy(r.payload)
    try:
        # Links are shown only when they point to an official host, exactly as on the working pages.
        for d in p["documents"]:
            d["pdf_url"] = d["pdf_url"] if is_safe_link(d["pdf_url"]) else ""
        for source in [p["dossier"]["source"], *[s["source"] for s in p["sittings"]]]:
            if source is not None:
                source["href"] = source["url"] if is_safe_link(source["url"]) else ""
        p["decisions"], p["amendments"], p["open_review_items"]
    except (KeyError, TypeError):
        return render(request, "releases/unreadable.html", {"r": r}, status=200)
    calls = {(s["number"], c["number"]): c for s in p["sittings"] for c in s["roll_calls"]}
    decisions = [{**d, "call": calls.get((d["sitting"], d["roll_call"]))} for d in p["decisions"]]
    newer = Release.objects.filter(dossier_code=code, number__gt=r.number).first()
    return render(request, "releases/release.html", {"r": r, "p": p, "decisions": decisions, "newer": newer,
                                                     "current": Dossier.objects.filter(legislature=p["dossier"]["legislature"], chamber=p["dossier"]["chamber"], number=p["dossier"]["number"]).exists()})


def _pin(request, number: str, code: str):
    """What the comparison views need to work from the frozen texts of a release, or the page that says the release
    cannot be displayed."""
    from types import SimpleNamespace

    from django.urls import reverse

    from reader.citation import Source

    from .frozen import frozen_stages

    r = _release(number)
    if r.dossier_code != code:
        raise Http404("That release is of another dossier.")
    try:
        stages = frozen_stages(r.payload)
        dossier = SimpleNamespace(code=code, title=r.payload["dossier"]["title"])
        # Checked here so that a payload of another layout gives the "cannot display" page, not an error later. A version
        # rests on the document its paragraphs are in and on each document that states those paragraphs are its text.
        sources = {d.code_raw: Source.of_export(d.source, d.code_raw)
                   for s in stages for d in [s.source().document, *(p.document for p in statements(s))]}
    except (KeyError, TypeError, ValueError):
        return None, render(request, "releases/unreadable.html", {"r": r}, status=200)
    urls = {"compare": reverse("release-compare", args=[r.number, code]), "change": reverse("release-change", args=[r.number, code])}
    current = Dossier.objects.filter(legislature=r.payload["dossier"]["legislature"], chamber=r.payload["dossier"]["chamber"],
                                     number=r.payload["dossier"]["number"]).exists()
    return dossier, {"stages": stages, "urls": urls, "sources": lambda document: sources[document.code_raw], "release_number": r.number,
                     "extra": {"release": r, "current": current, "newer": Release.objects.filter(dossier_code=code, number__gt=r.number).first()}}


@require_GET
def release_compare(request, number: str, code: str):
    """The comparison of two versions as release `number` froze them: the address restores versions, language and change."""
    dossier, pin = _pin(request, number, code)
    return pin if dossier is None else compare_response(request, dossier, page="releases/compare.html", pin=pin)


@require_GET
def release_change(request, number: str, code: str):
    dossier, pin = _pin(request, number, code)
    return pin if dossier is None else change_response(request, dossier, page="releases/change.html", pin=pin)
