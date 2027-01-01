"""Tell a check-in monitor (a "dead man's switch" service) that the nightly refresh started and how it ended.

Separate from the source fetcher on purpose: its own allowlist of exactly the one configured host, never a host that
sources are fetched from, https only, no redirect followed, a short timeout, and nothing about the run in the request.
The monitor learns three things: a run started, it ended well, or it failed. When no run reports at all, the monitor
notices by itself; that is the point of it. Standard library only; nothing here imports Django at module level, so
the settings module can use `checked_url`.
"""
from __future__ import annotations

import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlsplit

TIMEOUT = 10  # seconds; the run must not wait on the monitor
USER_AGENT = "BelgianLawDiff-refresh-checkin/1"  # fixed: no address of the operator, no version of the data
SUFFIXES = ("/start", "", "/fail")  # the convention of such services: started, succeeded, failed


def checked_url(value: str, source_hosts) -> str:
    """The check-in address without a trailing slash, or "" when none is configured. Raises ValueError saying why an
    address is refused: not https, not the default port, credentials or a query in it, or a host sources are fetched
    from (or any name under it, with or without the closing dot of a full DNS name)."""
    value = (value or "").strip()
    if not value:
        return ""
    if any(ch.isspace() for ch in value):
        raise ValueError("it holds a space")
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise ValueError(f"it is not a valid address ({exc})") from exc
    if parts.scheme != "https":
        raise ValueError("only an https:// address is accepted")
    host = (parts.hostname or "").lower().rstrip(".")  # "www.dekamer.be." is the same host, written in full
    if not host:
        raise ValueError("it names no host")
    if parts.username is not None or parts.password is not None:
        raise ValueError("it must not hold a user name or password")
    if port not in (None, 443):
        raise ValueError("only the default https port is accepted")
    if parts.query or parts.fragment:
        raise ValueError("it must not hold a query or a fragment: /start and /fail are added to the path")
    refused = {h.lower().rstrip(".").removeprefix("www.") for h in source_hosts}
    if any(host == name or host.endswith("." + name) for name in refused):
        raise ValueError(f"{host} is a host that sources are fetched from, or a part of its site; the check-in must go to the monitoring service")
    return value.rstrip("/")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The allowlist is the one configured host: a redirect is never followed, wherever it points."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise OSError(f"the monitor answered with a redirect (HTTP {code}), which is not followed")


def _get(url: str) -> None:
    """One GET to an address that checked_url accepted. Raises OSError (URLError and HTTPError are OSError) on any failure."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    with opener.open(request, timeout=TIMEOUT) as response:
        response.read(1024)  # the answer says nothing the run needs; read a little so the connection closes cleanly


def ping(suffix: str = "", *, report: Callable[[str], None] = lambda message: None) -> bool:
    """Request the configured address plus `suffix` ("/start", "" for success, "/fail"). True when a request was made
    and answered. Nothing is requested when no address is configured or the configured one is refused. A failure is
    passed to `report` and never raised: the monitor being unreachable must not fail the run it watches."""
    from django.conf import settings

    if suffix not in SUFFIXES:
        raise ValueError(f"unknown check-in {suffix!r}")
    try:
        base = checked_url(getattr(settings, "REFRESH_CHECKIN_URL", ""), settings.SOURCE_FETCH_HOSTS)
    except ValueError as exc:
        report(f"check-in address refused, nothing was sent: {exc}")
        return False
    if not base:
        return False
    try:
        _get(base + suffix)
    except (OSError, ValueError) as exc:  # network trouble, an HTTP error, a refused redirect, a malformed answer
        report(f"check-in failed ({suffix or 'success'}): {type(exc).__name__}: {exc}")
        return False
    return True
