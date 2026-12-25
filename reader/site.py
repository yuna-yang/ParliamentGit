"""The address of this site, for what leaves it as an absolute address: the feeds and the links to them.

It comes from the setting SITE_URL and never from the Host header of a request, so that the id of a feed entry is the
same whatever name a request used. Without the setting the request's own address is used in debug mode only (local
trials); otherwise there is no address, the feeds are not offered and the pages show no link to them.
"""
from django.conf import settings
from django.urls import reverse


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
