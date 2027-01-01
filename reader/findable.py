"""What search engines are told: whether they may list this site, which pages not, and the one address of each page.

SEARCH_ENGINES=0 (the default) keeps the whole site out: every answer carries `X-Robots-Tag: noindex`, and robots.txt
blocks nothing, because a search engine never reads the header of an answer it may not ask for. SEARCH_ENGINES=1 opens
the site: robots.txt then names the sitemap and blocks the pages of a single change, of which there are very many, and
the search results, the filtered lists and the report form keep the header.
"""
from __future__ import annotations

import re

from django.conf import settings
from django.http import Http404, HttpResponse
from django.urls import reverse
from django.utils.html import escape

from sources.models import Dossier

from .site import site_root

HEADER = "X-Robots-Tag"
# Never listed, by the name of the route. The change pages are here too: robots.txt blocks them, which saves the visits.
UNLISTED = {"search", "report", "report-sent", "document-cite", "compare-change", "release-change"}
# What filters the list on the start page (reader/views.py). Anything else, such as the mark a sharing site adds, does not.
FILTERS = {"q", "legislature", "compared", "status", "type", "has"}
CHANGE_PAGES = ("/d/*/compare/change/", "/r/*/d/*/compare/change/")
# A release repeats its dossier as it was on one day: the dossier's own page is the one to find.
LIVE = {"release": "dossier", "release-compare": "compare"}


class SearchEngineMiddleware:
    """First in the list, so that no answer leaves without it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.SEARCH_ENGINES or unlisted(request):
            response.headers[HEADER] = "noindex"
        return response


def unlisted(request) -> bool:
    match = getattr(request, "resolver_match", None)
    if match is None:
        return False
    return match.url_name in UNLISTED or (match.url_name == "index" and bool(FILTERS & set(request.GET)))


def main_address(request) -> dict:
    """Context processor: `main_address`, the one address of this page, and whether it is a page of a list. Empty for a
    page that is not to be listed, for a later page of a list with other options (it has other lines than the main address),
    for an unknown address and where the site does not know its own address."""
    match, root = request.resolver_match, site_root(request)
    if match is None or not match.url_name or not root or match.namespace or unlisted(request):
        return {"main_address": "", "main_address_pages": False}
    if "page" in request.GET and len(request.GET) > 1:
        return {"main_address": "", "main_address_pages": False}
    kwargs = dict(match.kwargs)
    name = match.url_name
    if name in LIVE:
        name = LIVE[name]
        kwargs.pop("number")
    if "code" in kwargs:  # 56K0949 opens the same dossier as 56K949
        kwargs["code"] = re.sub(r"(?<=[A-Z])0+(?=\d)", "", kwargs["code"])
    return {"main_address": root + reverse(name, kwargs=kwargs), "main_address_pages": "page" in request.GET}


def robots(request):
    lines = ["User-agent: *"]
    if settings.SEARCH_ENGINES:
        lines += [f"Disallow: {path}" for path in CHANGE_PAGES]
        if root := site_root(request):
            lines += ["", f"Sitemap: {root}{reverse('sitemap')}"]
    else:
        lines = ["# No page of this site is to be listed: every answer says so (X-Robots-Tag: noindex).",
                 "# Nothing is blocked here, because that header is only read when the page may be asked for.", *lines, "Disallow:"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def sitemap(request):
    """The start page and the main page of every dossier: many dossiers are reached only through the pages of the list.
    One file may name 50,000 addresses; a legislature has about 2,000 dossiers."""
    root = site_root(request)
    if not settings.SEARCH_ENGINES or not root:
        raise Http404("There is no sitemap while search engines are kept out.")
    paths = [reverse("index"), reverse("about"), *(reverse("dossier", args=[d.code]) for d in
             Dossier.objects.order_by("legislature", "chamber", "pk").only("legislature", "chamber", "number"))]
    body = "".join(f"<url><loc>{escape(root + path)}</loc></url>\n" for path in paths)
    return HttpResponse('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                        f"{body}</urlset>\n", content_type="application/xml; charset=utf-8")
