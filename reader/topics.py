"""Topic pages: the Eurovoc main descriptor the Chamber prints on a dossier page, and the dossiers that print it.

Only what is printed. A descriptor is the Chamber's own label, in Dutch and in capitals, kept as the page gives it:
nothing is translated, merged, split or assigned by software, and a dossier whose page prints no main descriptor is
on no topic page. The other printed rows (descriptors, candidate descriptors, free keywords) are shown on the
dossier's overview and have no pages.
"""
from __future__ import annotations

from django.core.paginator import Paginator
from django.db.models import Count, Exists, IntegerField, OuterRef
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.http import Http404
from django.shortcuts import render

from legislation.models import TextStage
from sources.models import Dossier, StageEvent

from .changes import main_type, type_gloss
from .site import feed_address

# The labels of the rows as the Dutch dossier page prints them (keys of Dossier.extra).
MAIN_DESCRIPTOR = "Eurovoc-hoofddescriptor"
PRINTED_ROWS = (("Eurovoc descriptoren", "Eurovoc descriptors"), ("Eurovoc kandidaat-descriptoren", "Eurovoc candidate descriptors"),
                ("Vrije trefwoorden", "Free keywords"))
PER_PAGE = 50
LABEL_MAX = 200


def with_descriptor():
    """Dossiers whose page prints a main descriptor, each with it as `descriptor`."""
    return (Dossier.objects.filter(extra__has_key=MAIN_DESCRIPTOR).exclude(**{f"extra__{MAIN_DESCRIPTOR}": ""})
            .annotate(descriptor=KeyTextTransform(MAIN_DESCRIPTOR, "extra")))


def printing(label: str):
    """Dossiers whose page prints `label` as main descriptor. The label is compared as the JSON value it is stored as:
    exactly, capitals and spaces included. A label no page could print (too long, or holding a NUL character, which
    PostgreSQL refuses in a query) matches nothing."""
    if len(label) > LABEL_MAX or "\x00" in label:
        return Dossier.objects.none()
    return Dossier.objects.filter(**{f"extra__{MAIN_DESCRIPTOR}": label})


def printed_descriptors(dossier: Dossier) -> dict:
    """What the dossier's page prints about its subject, as printed: {"main": label or "", "rows": [(name, values)]}."""
    main = dossier.extra.get(MAIN_DESCRIPTOR)
    rows = [(name, [part.strip() for part in value.split(" | ") if part.strip()])
            for key, name in PRINTED_ROWS if isinstance(value := dossier.extra.get(key), str) and value.strip()]
    return {"main": main if isinstance(main, str) else "", "rows": rows}


def topics(request):
    total = Dossier.objects.count()
    listed = list(with_descriptor().order_by().values("descriptor").annotate(dossiers=Count("pk")).order_by("descriptor"))
    covered = sum(row["dossiers"] for row in listed)
    return render(request, "reader/topics.html", {
        "topics": listed, "total": total, "covered": covered, "without": total - covered,
        "percent": round(100 * covered / total) if total else 0,
    })


def topic(request, label: str):
    dossiers = (printing(label)
                .annotate(n=Cast("number", IntegerField()), kind=main_type(),
                          compared=Exists(TextStage.objects.filter(dossier=OuterRef("pk"), order__gte=1)))  # a second version exists
                .order_by("-legislature", "-n"))
    paginator = Paginator(dossiers, PER_PAGE)
    if not paginator.count:
        raise Http404("No stored dossier prints that main descriptor.")
    page = paginator.get_page(request.GET.get("page"))  # an unknown or out-of-range page number gives the nearest page
    last: dict[int, StageEvent] = {}
    for event in StageEvent.objects.filter(dossier__in=[d.pk for d in page]).order_by("dossier_id", "on", "position"):
        last[event.dossier_id] = event  # the latest date; of two lines of one day, the one printed lower
    rows = [{"dossier": d, "kind": d.kind, "gloss": type_gloss(d.kind), "status": " + ".join(d.status_labels), "last": last.get(d.pk),
             "compared": d.compared} for d in page]
    return render(request, "reader/topic.html", {"label": label, "rows": rows, "page": page, "count": paginator.count,
                                                 "total": Dossier.objects.count(), "feed_url": feed_address(request, "topic-feed", label)})
