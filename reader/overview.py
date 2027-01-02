"""The overview of one legislature: coverage first, then the compared dossiers, then where its dossiers stand.

Everything is counted from stored records. The page names no actor and ranks no person or party. The table of
compared dossiers is in dossier order; a reader can ask for the dossiers with the most changed paragraphs first, which
is an order of the rows on request and no score: the four counts stay four counts.
"""
from __future__ import annotations

from collections import Counter
from statistics import median
from urllib.parse import urlencode

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count, F, IntegerField
from django.db.models.functions import Cast
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import render
from django.urls import reverse

from legislation.models import ChangeSummary
from sources.models import Document, Dossier, StageEvent

from .changes import DISCUSSION_FIGURES, LANGUAGES, NONE, cells, coverage, main_type, pages_read, type_gloss
from .sittings import vote_figures
from .views import MILESTONES, QUERY_MAX, stage_lane

PER_PAGE = 50
SORTS = (("number", "dossier number, newest first"), ("changed", "most paragraphs reworded (not counting renumbered only), moved, removed or added first"))


def compared_rows(legislature: int, lang: str, kind: str, sort: str, page_number) -> dict:
    """One page of the dossiers that have current stored counts in one language."""
    rows = (ChangeSummary.objects.counted().filter(dossier__legislature=legislature, language=lang)
            .annotate(kind=main_type("dossier"), n=Cast("dossier__number", IntegerField()), changed_total=F("reworded") - F("renumbered") + F("moved") + F("removed") + F("added")))
    kinds = Counter(rows.values_list("kind", flat=True))
    total = sum(kinds.values())
    if kind:
        rows = rows.filter(kind="" if kind == NONE else kind)
    order = ("-changed_total", "-n") if sort == "changed" else ("-n",)
    paginator = Paginator(rows.select_related("dossier", "from_stage__document", "to_stage__document").order_by(*order), PER_PAGE)
    page = paginator.get_page(page_number)  # an unknown or out-of-range page number gives the nearest page
    ids = [row.dossier_id for row in page]
    committees: dict[int, list[str]] = {}
    for event in StageEvent.objects.filter(dossier__in=ids).order_by("dossier_id", "position"):
        names = committees.setdefault(event.dossier_id, [])
        if stage_lane(event.stage_label) == "committee" and event.organ and event.organ not in names:
            names.append(event.organ)
    # Amendment documents as the dossier page lists them; how many of the sheets were read is in the coverage figures.
    amendments = dict(Document.objects.filter(dossier__in=ids, body=F("dossier__chamber"), type_label__istartswith="AMENDEMENT")
                      .order_by().values_list("dossier").annotate(count=Count("id")))
    for row in page:
        row.gloss = type_gloss(row.kind)
        row.committees = committees.get(row.dossier_id, [])
        row.amendment_documents = amendments.get(row.dossier_id, 0)
        row.detected = row.to_stage.origin == "detected"
        row.from_main = row.from_stage.document.is_main
        row.cells = cells(row)
    options = [{"value": label or NONE, "label": label or "no type printed", "gloss": type_gloss(label), "count": count}
               for label, count in sorted(kinds.items(), key=lambda item: (-item[1], item[0]))]
    return {"page": page, "found": paginator.count, "total": total, "options": options}


def not_counted_rows(legislature: int, lang: str) -> list:
    """The compared dossiers whose paragraphs were not counted in one language, with the stored reason; of every type."""
    return list(ChangeSummary.objects.current().exclude(not_counted="").filter(dossier__legislature=legislature, language=lang)
                .select_related("dossier", "from_stage", "to_stage").annotate(n=Cast("dossier__number", IntegerField())).order_by("-n"))


def where_bills_stop(legislature: int) -> dict:
    """Dossiers by the status the Chamber prints, exactly as printed, split by the type of the main document. Nothing
    is inferred: a page without a status is counted as such, a combined label stays combined."""
    fields = [field for _, field, _ in MILESTONES]
    records = Dossier.objects.filter(legislature=legislature).annotate(kind=main_type()).values("status_labels", "kind", "number", *fields)
    groups: dict[tuple, dict[str, list]] = {}
    early = []
    for record in records:
        groups.setdefault(tuple(record["status_labels"]), {}).setdefault(record["kind"], []).append(record)
        if record["submitted_on"] and record["chamber_vote_on"] and record["chamber_vote_on"] < record["submitted_on"]:
            early.append(f"{legislature}K{record['number']}")
    base = reverse("index")

    def cell(status: tuple, kind: str | None, members: list) -> dict:
        query = [("legislature", legislature)] + [("status", label) for label in (status or (NONE,))]
        if kind is not None:
            query.append(("type", kind or NONE))
        days = [(r["chamber_vote_on"] - r["submitted_on"]).days for r in members if r["submitted_on"] and r["chamber_vote_on"]]
        return {
            "kind": kind, "label": "all types" if kind is None else kind or "no type printed", "gloss": type_gloss(kind or ""),
            "group": f"{' + '.join(status)}|{'*' if kind is None else kind}",
            "count": len(members), "href": f"{base}?{urlencode(query)}",
            "dates": [{"count": sum(1 for r in members if r[field]), "href": f"{base}?{urlencode(query + [('has', key)])}"} for key, field, _ in MILESTONES],
            "both": len(days), "both_href": f"{base}?{urlencode(query + [('has', 'submitted'), ('has', 'chamber_vote')])}",
            "median": f"{median(days):g}" if days else "",
        }

    statuses = []
    for status, by_kind in groups.items():
        everything = [record for members in by_kind.values() for record in members]
        statuses.append({"text": " + ".join(status) or "no status printed", "printed": bool(status), "all": cell(status, None, everything),
                         "kinds": [cell(status, kind, members) for kind, members in sorted(by_kind.items(), key=lambda item: (-len(item[1]), item[0]))]})
    statuses.sort(key=lambda s: (-s["all"]["count"], s["text"]))
    return {"statuses": statuses, "early": sorted(early, key=lambda code: int(code.split("K")[1]))}


def overview(request, legislature: str):
    legislature = int(legislature)
    if not Dossier.objects.filter(legislature=legislature).exists():
        raise Http404("No dossier of that legislature is stored.")
    lang, sort, kind = request.GET.get("lang", "nl"), request.GET.get("sort", "number"), request.GET.get("type", "")
    if lang not in dict(LANGUAGES) or sort not in dict(SORTS) or len(kind) > QUERY_MAX or "\x00" in kind:
        return HttpResponseBadRequest("Unknown language, sort order or type.", content_type="text/plain")
    figures = [f for f in coverage(legislature) if settings.DISCUSSION_SHOWN or f["key"] not in DISCUSSION_FIGURES] + vote_figures(legislature)
    by_key = {figure["key"]: figure["value"] for figure in figures}
    keep = urlencode([(key, value) for key, value, default in (("type", kind, ""), ("lang", lang, "nl"), ("sort", sort, "number")) if value != default])
    return render(request, "reader/overview.html", {
        "pages_read": pages_read(),
        "legislature": legislature, "figures": figures, "by_software": by_key["by_software"], "compared": by_key["compared"],
        "table": compared_rows(legislature, lang, kind, sort, request.GET.get("page")), "stop": where_bills_stop(legislature),
        "not_counted": not_counted_rows(legislature, lang),
        "lang": lang, "lang_name": dict(LANGUAGES)[lang], "languages": LANGUAGES, "sort": sort, "sorts": SORTS, "kind": kind, "keep": keep,
        "milestones": [text for _, _, text in MILESTONES],
    })
