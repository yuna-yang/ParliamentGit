"""What the scheduled refresh recorded as changed at the Chamber: the list of recent changes, the changes of the last
run, and the short list on a dossier's overview. Everything shown is a stored ChangeEvent (sources.refresh): the value
before and after as the source printed it, or as software found it for a version."""
import json
import re
from datetime import date
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_safe

from sources.hosts import is_safe_link
from sources.models import ChangeEvent, RefreshRun
from sources.refresh import COMPARED

from .citation import SITE
from .site import feed_address
from .views import PER_PAGE, BadQuery, get_dossier, read_query

KIND_LABELS = dict(ChangeEvent.KINDS)
MILESTONE_LABELS = {
    "submitted_on": "Submitted", "chamber_vote_on": "Chamber vote (date as listed)", "senate_vote_on": "Senate vote (date as listed)",
    "law_dated_on": "Law dated", "gazette_published_on": "Published in the Official Gazette",
}
OVERVIEW_LIMIT = 5
VALUE_MAX = 300
_DOSSIER = re.compile(r"\d{1,3}K\d{1,5}", re.ASCII)


def _day(value) -> str:
    """A stored ISO date as the other pages print dates; anything else as it is."""
    try:
        return f"{date.fromisoformat(value):%d %B %Y}".lstrip("0")
    except (TypeError, ValueError):
        return str(value)


def _plain(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text if len(text) <= VALUE_MAX else text[:VALUE_MAX] + " …"


# A line of a value is a list of parts. A part the source printed is Dutch and is marked as such in the page; a part
# worded here (a count, a date, a label of this application) is in the language of the page.
PRINTED_FIELDS = ("title", "gazette_number")  # of an "other" change: the fields that hold text as the page prints it


def _printed(text) -> dict:
    return {"text": text, "nl": True}


def _said(text) -> dict:
    return {"text": text, "nl": False}


def _status(labels, none: str) -> dict:
    return _printed(" · ".join(labels)) if labels else _said(none)


def _fields(values) -> list[list[dict]]:
    """The parts of an "other" change, one line each."""
    if not isinstance(values, dict):
        return [[_said(_plain(values))]] if values not in (None, "", [], {}) else []
    return [[_printed(_plain(v))] if name == "title" else [_said(f"{name}: "), (_printed if name in PRINTED_FIELDS and isinstance(v, str) else _said)(_plain(v))]
            for name, v in sorted(values.items())]


def shown(event: ChangeEvent) -> dict:
    """One event as the pages print it: what changed, and the lines of its value before and after. The stored JSON was
    written by sources.refresh; a shape this code does not know is printed as it is stored rather than hidden."""
    before, after, kind = event.before, event.after, event.kind
    what, was, now, note = KIND_LABELS.get(kind, kind).capitalize(), [], [], ""
    try:
        if kind == "dossier-new":
            what = "Dossier read for the first time"
            now = [[_printed(after["title"])], [_said(f"{len(after['documents'])} document(s) listed")],
                   [_said("status printed: "), _status(after["status_labels"], "none")]]
        elif kind == "document-listed":
            what = f"Document {event.subject} listed"
            now = [[_printed(after["type_label"]) if after["type_label"] else _said("no type printed")]]
            now += [[_said(f"filed {_day(after['filed_on'])}")]] if after["filed_on"] else []
        elif kind == "status-changed":
            what = "Status as printed"
            was, now = [[_status(before, "no status printed")]], [[_status(after, "no status printed")]]
        elif kind == "milestone-added":
            what = f"Date added: {MILESTONE_LABELS.get(event.subject, event.subject)}"
            now = [[_said(_day(after))]]
        elif kind == "calendar-added":
            what = "Line added to the procedure calendar"
            now = [[_said(f"{_day(after['on'])} · "), _printed(f"{after['stage_label']} · {after['label']}")]]
            now += [[_printed(after["organ"])]] if after["organ"] else []
        elif kind == "text-stored":
            what = f"Text of document {event.subject} stored"
            was = [[_said(f"text read from another copy ({before['copy'][:12]})")]] if before else []
            now = [[_said(f"{after['pages']} page(s) read; digest of the copy {after['copy'][:12]}")]]
        elif kind in ("version-found", "version-changed"):  # the label of a version is this application's, not the source's
            what = "Version found by software" if kind == "version-found" else "Version found by software changed"
            was = [[_said(f"{before['label']} (document {before['document']})")]] if before else []
            now = [[_said(f"{after['label']} (document {after['document']})" if after else "no longer found")]]
            note = "found by software, not checked by an editor"
        else:
            what = f"Other change on the dossier page: {event.subject}" if event.subject else "Other change on the dossier page"
            was, now = _fields(before), _fields(after)
    except (KeyError, TypeError):
        was, now = _fields(before), _fields(after)
    url = event.snapshot.url
    return {"event": event, "what": what, "before": was, "after": now, "note": note, "source_href": url if is_safe_link(url) else "",
            "is_page": event.snapshot.kind != "pdf"}


def listed(events) -> list[dict]:
    return [shown(e) for e in events]


def for_dossier(dossier) -> dict:
    """The last changes recorded for one dossier, for its overview."""
    events = list(ChangeEvent.objects.filter(dossier=dossier).select_related("snapshot", "dossier")[:OVERVIEW_LIMIT + 1])
    return {"recent": listed(events[:OVERVIEW_LIMIT]), "recent_more": len(events) > OVERVIEW_LIMIT}


def _page_number(params: dict) -> int:
    number = params.get("page", "1")
    if not (number.isascii() and number.isdigit() and len(number) <= 6 and int(number) >= 1):
        raise BadQuery("Parameter 'page' must be a page number, 1 or higher.")
    return int(number)


def _page(events, number: int):
    """Page `number` of the events, fifty to a page; Http404 past the last page."""
    paginator = Paginator(events, PER_PAGE)
    if number > paginator.num_pages:
        raise Http404("The list has no such page.")
    return paginator, paginator.page(number)


def checked_kind(params: dict) -> str:
    """The kind of change a query asks for ("" for every kind), for the page and for the feed alike."""
    kind = params.get("kind", "")
    if kind and kind not in KIND_LABELS:
        raise BadQuery(f"Unknown kind of change. This address takes: {', '.join(KIND_LABELS)}.")
    return kind


@require_safe
def recent_changes(request):
    """Every recorded change, newest first, fifty to a page; optionally of one kind or one dossier."""
    try:
        params = read_query(request.GET, ("kind", "dossier", "page"))
        kind, code, number = checked_kind(params), params.get("dossier", ""), _page_number(params)
        if code and not _DOSSIER.fullmatch(code):
            raise BadQuery("Parameter 'dossier' must be a dossier code such as 56K0456.")
    except BadQuery as exc:
        return HttpResponseBadRequest(str(exc), content_type="text/plain; charset=utf-8")
    dossier = get_dossier(code) if code else None
    events = ChangeEvent.objects.select_related("dossier", "snapshot")
    if kind:
        events = events.filter(kind=kind)
    if dossier is not None:
        events = events.filter(dossier=dossier)
    paginator, page = _page(events, number)
    return render(request, "reader/recent_changes.html", {
        "page": page, "rows": listed(page.object_list), "found": paginator.count, "kind": kind, "kinds": ChangeEvent.KINDS, "dossier": dossier,
        "keep": urlencode([(k, v) for k, v in (("kind", kind), ("dossier", dossier.code if dossier else "")) if v]),
        "any_recorded": bool(paginator.count) or ChangeEvent.objects.exists(),
        "last_run": RefreshRun.objects.filter(ended_at__isnull=False).first(),
        # The feed of what is listed: of the dossier when one is selected (every kind), else of the site, of the kind selected.
        "feed_url": (feed_address(request, "dossier-feed", dossier.code) if dossier is not None
                     else feed_address(request, "changes-feed", query=urlencode({"kind": kind}) if kind else "")),
        "feed_title": (f"{SITE}: changes of dossier {dossier.code}" if dossier is not None
                       else f"{SITE}: recorded changes{f' ({KIND_LABELS[kind]})' if kind else ''}"),
    })


@require_safe
def changed_since_last_run(request):
    """What the last refresh run that ended recorded, newest first, fifty to a page. A run that was interrupted, ended
    on an error or was closed by an operator is shown as one that did not finish, never as one that found nothing."""
    try:
        number = _page_number(read_query(request.GET, ("page",)))
    except BadQuery as exc:
        return HttpResponseBadRequest(str(exc), content_type="text/plain; charset=utf-8")
    run = RefreshRun.objects.filter(ended_at__isnull=False).first()
    context = {"run": run}
    if run is not None:
        counts = run.counts or {}
        pages, numbers = counts.get("pages", {}), counts.get("numbers", {})
        events = ChangeEvent.objects.filter(run=run)
        paginator, page = _page(events.select_related("dossier", "snapshot"), number)
        context |= {
            "page": page, "rows": listed(page.object_list), "found": paginator.count,
            "dossiers": events.order_by().values("dossier").distinct().count(),
            "compared": sum(pages.get(name, 0) for name in COMPARED) + numbers.get("new", 0), "new": numbers.get("new", 0),
            "open": counts.get("candidates", {}).get("open"), "final": counts.get("candidates", {}).get("final"),
            "problems": len(run.problems or []), "unfinished": not run.completed,
        }
    elif number > 1:
        raise Http404("The list has no such page.")
    return render(request, "reader/changes_latest.html", context)
