"""The address of this site, for what leaves it as an absolute address: the feeds and the links to them.

It comes from the setting SITE_URL and never from the Host header of a request, so that the id of a feed entry is the
same whatever name a request used. Without the setting the request's own address is used in debug mode only (local
trials); otherwise there is no address, the feeds are not offered and the pages show no link to them.
"""
from django.conf import settings
from django.urls import reverse

from sources.bulk import curated_reason


def site_root(request) -> str:
    """`https://host` without a closing slash, or "" when this site does not know its address."""
    if settings.SITE_URL:
        return settings.SITE_URL
    if settings.DEBUG:
        return f"{request.scheme}://{request.get_host()}"
    return ""


def feed_address(request, name: str, *args, query: str = "") -> str:
    """The absolute address of the feed route `name`, or "" when feeds are not offered."""
    root = site_root(request)
    return f"{root}{reverse(name, args=args)}{'?' + query if query else ''}" if root else ""


def dossier_follow(request, dossier) -> dict:
    """What a page shows about following one dossier: the address of its feed, or, for a dossier an editor prepared,
    that it is not offered as a feed (the scheduled refresh does not follow such a dossier, so its feed gets nothing
    new). Where feeds are not offered at all, neither."""
    if not site_root(request):
        return {"feed_url": "", "not_followed": False}
    if curated_reason(dossier.code, dossier):
        return {"feed_url": "", "not_followed": True}
    return {"feed_url": feed_address(request, "dossier-feed", dossier.code), "not_followed": False}
