"""Atom feeds of the recorded changes: the whole site, one dossier, the dossiers of one topic.

A feed is the stored ChangeEvent rows (sources.refresh) and nothing else, worded by the same function as the pages
(reader.recent.shown). What a request needs is read once into one `Loaded` value: the validators of a conditional
request are made from the stored values in it, and the entries are worded and the document written only when the
reader does not hold it already (wording a hundred summaries is most of the work of an answer).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.syndication.views import Feed
from django.http import Http404, HttpResponseBadRequest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.utils.feedgenerator import Atom1Feed
from django.views.decorators.http import condition, require_safe

from sources.bulk import curated_reason
from sources.models import ChangeEvent, Dossier, RefreshRun

from . import topics
from .citation import SITE
from .recent import KIND_LABELS, checked_kind, shown
from .site import site_root
from .views import BadQuery, get_dossier, read_query

FEED_LIMIT = 100
FEED_MAX_AGE = 3600  # seconds; the refresh runs once a night, so an hour's delay is small against it
HEADLINE_MAX = 120
WORDING = "1"  # raise it when the wording of a title or a summary changes, so that readers fetch the document once more
PRINTS_A_DATE = ("milestone-added", "calendar-added")  # kinds whose value is a date the Chamber's page prints
OWN_WORK = ("text-stored", "version-found", "version-changed")  # what this site did itself: nothing changed at the Chamber
COVERED = (
    "Changes are recorded only from this site's first refresh run onwards and only for what the refresh reads: the dossier pages "
    "of the Chamber (a new dossier, a document newly listed, the status, the dates and the calendar lines as printed), the texts "
    "this site stores and the versions software finds in them, which no editor checked. Dossiers prepared by an editor, the content "
    "of amendments and the votes are not followed. The time of an entry is when this site noticed the change, not when it happened "
    f"at the Chamber. At most {FEED_LIMIT} entries, newest first; the page of recent changes lists them all."
)


@dataclass(frozen=True)
class Loaded:
    root: str  # the address of this site
    title: str
    subtitle: str
    page_url: str  # the page the feed belongs to
    self_url: str
    rights: str
    licence_url: str
    updated: datetime
    events: tuple  # of ChangeEvent, newest first, with dossier and snapshot
    etag: str


def _flat(lines) -> str:
    return "; ".join("".join(part["text"] for part in line) for line in lines)


def headline(row: dict) -> str:
    """The title of an entry: the dossier and what changed, with the values as the pages print them."""
    event = row["event"]
    code = event.dossier.code
    if event.kind == "status-changed" and row["before"] and row["after"]:
        return f"{code}: status changed from {_flat(row['before'])} to {_flat(row['after'])}"
    text = f"{code}: {row['what'][:1].lower()}{row['what'][1:]}"
    if row["after"] and event.kind != "text-stored":  # of a stored text the new value is a page count and a digest
        value = _flat(row["after"][:1])
        text += f": {value if len(value) <= HEADLINE_MAX else value[:HEADLINE_MAX] + ' …'}"
    note = row["note"]
    if note and "found by software" in text:  # the note of a version; the headline says "found by software" already
        note = note.removeprefix("found by software, ")
    return f"{text} ({note})" if note else text


def _entry(event: ChangeEvent, root: str) -> dict:
    row = shown(event)
    dossier_url = root + reverse("dossier", args=[event.dossier.code])
    prints_a_date = event.kind in PRINTS_A_DATE or (event.kind == "document-listed" and isinstance(event.after, dict) and bool(event.after.get("filed_on")))
    summary = render_to_string("reader/feed_entry.html", {"row": row, "event": event, "dossier": event.dossier, "dossier_url": dossier_url,
                                                          "prints_a_date": prints_a_date, "own_work": event.kind in OWN_WORK})
    return {"id": f"{root}{reverse('changes')}#event-{event.pk}", "title": headline(row), "summary": summary, "link": dossier_url,
            "via": row["source_href"], "at": event.detected_at}


def _rights() -> tuple[str, str]:
    name, url = settings.DATA_LICENCE_NAME, settings.DATA_LICENCE_URL
    compilation = (f"is offered under {name}{f' ({url})' if url else ''}" if name else "has a licence not yet chosen by the publisher")
    return (f"Official acts carry no copyright in Belgium; the documents of the Chamber remain the authority. "
            f"This site's own compilation of the records {compilation}."), url


def _scope(request, which: str, root: str, **kwargs) -> tuple:
    """(events, title, sentence about the scope, what says the sentence for a feed without entries, page address, feed address)."""
    events = ChangeEvent.objects.all()
    if which == "site":
        kind = checked_kind(read_query(request.GET, ("kind",)))
        query = f"?{urlencode({'kind': kind})}" if kind else ""
        if kind:
            events = events.filter(kind=kind)
        return (events, f"{SITE}: recorded changes{f' ({KIND_LABELS[kind]})' if kind else ''}",
                f"Recorded changes of the kind “{KIND_LABELS[kind]}”. " if kind else "",
                lambda: "No change of this kind has been recorded yet. " if kind else "No change has been recorded yet. ",
                root + reverse("changes") + query, root + reverse("changes-feed") + query)
    read_query(request.GET, ())
    if which == "dossier":
        dossier = get_dossier(kwargs["code"])
        code = dossier.code
        return (events.filter(dossier=dossier), f"{SITE}: changes of dossier {code}",
                f"Recorded changes of dossier {code}, “{' '.join(dossier.title.split())}” (the title as the Chamber prints it). ",
                lambda: ("No change is recorded for this dossier: an editor prepared it and the scheduled refresh does not follow it. "
                         if curated_reason(code, dossier) else "No change has been recorded for this dossier yet. "),
                root + reverse("dossier", args=[code]), root + reverse("dossier-feed", args=[code]))
    label = kwargs["label"]
    printing = topics.printing(label)
    count = printing.count()
    if not count:
        raise Http404("No stored dossier prints that main descriptor.")
    total, covered = Dossier.objects.count(), topics.with_descriptor().count()
    return (events.filter(dossier__in=printing), f"{SITE}: changes of dossiers under {label}",
            f"Recorded changes of the {count} dossier{'s' if count != 1 else ''} whose page prints “{label}” as Eurovoc main descriptor. "
            f"The Chamber's pages print a main descriptor on {covered} of the {total} stored dossiers ({round(100 * covered / total)}%); "
            "a dossier that prints another main descriptor, or none, is not in this feed. ",
            lambda: "No change has been recorded for these dossiers yet. ",
            root + reverse("topic", args=[label]), root + reverse("topic-feed", args=[label]))


def load(request, which: str, **kwargs) -> Loaded:
    """Everything one feed answer is made of. Http404 for a feed that does not exist, BadQuery for a query it does not take."""
    root = site_root(request)
    if not root:
        raise Http404("Feeds are not offered here: the address of this site (SITE_URL) is not set.")
    events, title, scope, when_empty, page_url, self_url = _scope(request, which, root, **kwargs)
    events = tuple(events.select_related("dossier", "snapshot")[:FEED_LIMIT])
    subtitle = f"{scope}{'' if events else when_empty()}{COVERED}"
    rights, licence_url = _rights()
    # Without an entry the feed is as old as the last run that looked; before any run, as old as this answer (which is
    # then left out of the tag, so that a reader who holds the document is still told that nothing changed).
    updated = events[0].detected_at if events else RefreshRun.objects.filter(ended_at__isnull=False).values_list("ended_at", flat=True).first()
    # The tag is made from every stored value an entry is worded from and from the texts of the feed, so it changes
    # when any of them does. Weak: it stands for what the document says, not for the bytes sent.
    said = json.dumps([WORDING, title, subtitle, page_url, self_url, rights, licence_url, updated.isoformat() if updated else "",
                       [[e.pk, e.detected_at.isoformat(), e.kind, e.subject, e.before, e.after, e.dossier.code, e.dossier.title,
                         e.snapshot.url, e.snapshot.kind, e.snapshot.sha256] for e in events]], ensure_ascii=False, sort_keys=True)
    etag = f'W/"{hashlib.sha256(said.encode()).hexdigest()[:32]}"'
    return Loaded(root=root, title=title, subtitle=subtitle, page_url=page_url, self_url=self_url, rights=rights, licence_url=licence_url,
                  updated=updated or timezone.now(), events=events, etag=etag)


class ChangeAtom(Atom1Feed):
    """Atom 1.0 as Django writes it, with the licence of the feed, the official address of each entry, and a time
    for a feed without entries (the stock generator would give the moment of the answer)."""

    def latest_post_date(self):
        return self.feed["updated"]

    def add_root_elements(self, handler):
        super().add_root_elements(handler)
        if self.feed["licence_url"]:
            handler.addQuickElement("link", "", {"rel": "license", "href": self.feed["licence_url"]})

    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)
        if item["via"]:  # where the information comes from: the official page or PDF the stored copy was taken from
            handler.addQuickElement("link", "", {"rel": "via", "href": item["via"]})


class ChangesFeed(Feed):
    """Writes the Loaded value the view put on the request. Every address it is given is absolute already, so nothing
    here is completed from the request's host."""

    feed_type = ChangeAtom
    author_name = SITE

    def get_object(self, request, *args, **kwargs) -> Loaded:
        return request.feed

    def title(self, feed): return feed.title
    def subtitle(self, feed): return feed.subtitle
    def link(self, feed): return feed.page_url
    def feed_url(self, feed): return feed.self_url
    def feed_guid(self, feed): return feed.self_url
    def feed_copyright(self, feed): return feed.rights
    def feed_extra_kwargs(self, feed): return {"updated": feed.updated, "licence_url": feed.licence_url}
    def items(self, feed): return [_entry(event, feed.root) for event in feed.events]
    def item_title(self, item): return item["title"]
    def item_description(self, item): return item["summary"]
    def item_link(self, item): return item["link"]
    def item_guid(self, item): return item["id"]
    def item_pubdate(self, item): return item["at"]
    def item_updateddate(self, item): return item["at"]
    def item_extra_kwargs(self, item): return {"via": item["via"]}


_answer = condition(etag_func=lambda request, **kwargs: request.feed.etag,
                    last_modified_func=lambda request, **kwargs: request.feed.updated)(ChangesFeed())


def _view(which: str):
    @require_safe
    def view(request, **kwargs):
        try:
            request.feed = load(request, which, **kwargs)
        except BadQuery as exc:
            return HttpResponseBadRequest(str(exc), content_type="text/plain; charset=utf-8")
        response = _answer(request, **kwargs)  # 304 without writing the document when the reader holds it
        patch_cache_control(response, public=True, max_age=FEED_MAX_AGE)
        response["Access-Control-Allow-Origin"] = "*"  # public, read-only, no credentials
        return response
    return view


site_feed, dossier_feed, _topic_feed = _view("site"), _view("dossier"), _view("topic")


def topic_feed(request, label: str):
    """The feed of a descriptor. Its address is matched before the topic page's, whose label may hold any character:
    a descriptor that itself ends in "/feed" keeps its page."""
    try:
        return _topic_feed(request, label=label)
    except Http404:
        if topics.printing(f"{label}/feed").exists():
            return topics.topic(request, f"{label}/feed")
        raise
