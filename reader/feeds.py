"""Atom feeds of the recorded changes: the whole site, one dossier, the dossiers of one topic.

A feed is the stored ChangeEvent rows (sources.refresh) and nothing else, worded by the same function as the pages
(reader.recent.shown). What a request needs is read once into one `Loaded` value: the validators of a conditional
request are made from the stored values in it, and the entries are worded and the document written only when the
reader does not hold it already (wording a hundred summaries is most of the work of an answer).

A stored value may hold a character that XML 1.0 does not allow (the database takes them; the HTML pages show them).
The writer replaces each by U+FFFD, so that one such value cannot take a feed away from every reader; the stored
value stays as it is.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.syndication.views import Feed
from django.db.models import Max
from django.http import Http404, HttpResponseBadRequest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.utils.feedgenerator import Atom1Feed
from django.utils.xmlutils import SimplerXMLGenerator
from django.views.decorators.http import condition, require_safe

from sources.bulk import curated_reason
from sources.models import ChangeEvent, Dossier, RefreshRun, SourceSnapshot

from . import topics
from .citation import SITE
from .recent import KIND_LABELS, checked_kind, shown
from .site import site_root
from .views import BadQuery, get_dossier, read_query

FEED_LIMIT = 100
FEED_MAX_AGE = 3600  # seconds; the refresh runs once a night, so an hour's delay is small against it
# Last-Modified counts whole seconds, so of two changes within one second it cannot tell the second from the first:
# a reader that sends only If-Modified-Since would be told "not modified" and miss the later one. A time is therefore
# given as Last-Modified only once it is this old: the second is over and a write stamped in it is committed (the
# refresh stamps its events at the end of the transaction that writes them). Until then the answer has the ETag alone.
SETTLED_AFTER = timedelta(seconds=60)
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
    updated: datetime  # what the document gives as its time
    modified: datetime | None  # the same as Last-Modified, when it can serve as a validator (see SETTLED_AFTER)
    events: tuple  # of ChangeEvent, newest first, with dossier and snapshot
    etag: str


_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")  # the complement of Char in XML 1.0, section 2.2


def xml_text(text: str) -> str:
    """`text` with every character XML 1.0 does not allow replaced by U+FFFD, the sign for a character that cannot be given."""
    return _NOT_XML.sub("\ufffd", text)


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
    if which == "dossier":
        read_query(request.GET, ())
        dossier = get_dossier(kwargs["code"])
        code = dossier.code
        # Said with entries too: a dossier an editor prepared after changes were recorded keeps them and gets no more.
        left_alone = bool(curated_reason(code, dossier))
        return (events.filter(dossier=dossier), f"{SITE}: changes of dossier {code}",
                f"Recorded changes of dossier {code}, “{' '.join(dossier.title.split())}” (the title as the Chamber prints it). "
                + ("An editor prepared this dossier and the scheduled refresh does not follow it: no new change is recorded for it. " if left_alone else ""),
                lambda: "No change is recorded for this dossier. " if left_alone else "No change has been recorded for this dossier yet. ",
                root + reverse("dossier", args=[code]), root + reverse("dossier-feed", args=[code]))
    label = kwargs["label"]
    printing = topics.printing(label)
    count = printing.count()
    if not count:
        raise Http404("No stored dossier prints that main descriptor.")
    read_query(request.GET, ())  # after the check above: the page of a descriptor that ends in "/feed" reads its own query (topic_feed)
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
    # Without an entry the feed is as old as the last time this site looked: the end of the last run that ended, and
    # before any run the newest stored copy of a source. Only a database that holds nothing has no such time; the
    # document then carries the time of the answer, which is left out of the tag and is not given as Last-Modified.
    updated = (events[0].detected_at if events
               else RefreshRun.objects.filter(ended_at__isnull=False).values_list("ended_at", flat=True).first()
               or SourceSnapshot.objects.aggregate(newest=Max("retrieved_at"))["newest"])
    # The tag is made from every stored value an entry is worded from and from the texts of the feed, so it changes
    # when any of them does. Weak: it stands for what the document says, not for the bytes sent.
    said = json.dumps([WORDING, title, subtitle, page_url, self_url, rights, licence_url, updated.isoformat() if updated else "",
                       [[e.pk, e.detected_at.isoformat(), e.kind, e.subject, e.before, e.after, e.dossier.code, e.dossier.title,
                         e.snapshot.url, e.snapshot.kind, e.snapshot.sha256] for e in events]], ensure_ascii=False, sort_keys=True)
    etag = f'W/"{hashlib.sha256(said.encode()).hexdigest()[:32]}"'
    now = timezone.now()
    return Loaded(root=root, title=title, subtitle=subtitle, page_url=page_url, self_url=self_url, rights=rights, licence_url=licence_url,
                  updated=updated or now, modified=updated if updated and now - updated >= SETTLED_AFTER else None, events=events, etag=etag)


class _Writer(SimplerXMLGenerator):
    """Django's XML writer, given only characters XML 1.0 allows: on its own it refuses a control character with an
    exception (the answer would be 500) and writes U+FFFE and an attribute value as they are (a document no parser
    reads). Every text and every attribute value of a feed passes here."""

    def characters(self, content):
        super().characters(xml_text(content))

    def startElement(self, name, attrs):
        super().startElement(name, {key: xml_text(value) for key, value in attrs.items()})


class ChangeAtom(Atom1Feed):
    """Atom 1.0 as Django writes it, with the licence of the feed, the official address of each entry, a time for a
    feed without entries (the stock generator would give the moment of the answer), and the writer above."""

    def write(self, outfile, encoding):  # Atom1Feed.write, with the writer above
        handler = _Writer(outfile, encoding, short_empty_elements=True)
        handler.startDocument()
        handler.startElement("feed", self.root_attributes())
        self.add_root_elements(handler)
        self.write_items(handler)
        handler.endElement("feed")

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
                    last_modified_func=lambda request, **kwargs: request.feed.modified)(ChangesFeed())


def _view(which: str):
    @require_safe
    def view(request, **kwargs):
        try:
            request.feed = load(request, which, **kwargs)
        except BadQuery as exc:
            return HttpResponseBadRequest(str(exc), content_type="text/plain; charset=utf-8")
        response = _answer(request, **kwargs)  # 304 without writing the document when the reader holds it
        if request.feed.modified is None:  # Django's feed view gives the time of the document as Last-Modified by itself
            del response["Last-Modified"]
        patch_cache_control(response, public=True, max_age=FEED_MAX_AGE)
        response["Access-Control-Allow-Origin"] = "*"  # public, read-only, no credentials
        return response
    return view


site_feed, dossier_feed, _topic_feed = _view("site"), _view("dossier"), _view("topic")


def topic_feed(request, label: str):
    """The feed of a descriptor. Its address is matched before the topic page's, whose label may hold any character:
    a descriptor that itself ends in "/feed" keeps its page, with the page's own query. Only when dossiers print both
    "X" and "X/feed" is this address the feed of "X" and the page of "X/feed" out of reach; no stored descriptor
    holds a slash (2026-12-25), and the Chamber prints its descriptors in capitals."""
    try:
        return _topic_feed(request, label=label)
    except Http404:
        if topics.printing(f"{label}/feed").exists():
            return topics.topic(request, f"{label}/feed")
        raise
