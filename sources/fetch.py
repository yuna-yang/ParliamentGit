"""Polite, bounded HTTP retrieval of official pages. Standard library only."""
from __future__ import annotations

import http.client
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

from django.conf import settings


class FetchError(RuntimeError):
    """Retrieval refused or failed; the message says why and for which URL. `status` is the HTTP status when the
    server answered with an error, so a caller can tell "no such page" (404) from trouble."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class FetchTooLarge(FetchError):
    """The response is, or declares itself, larger than the policy allows. Not a sign of trouble at the site."""


def site_key(host: str) -> str:
    """dekamer.be and lachambre.be (with or without www) are one server: space requests across all of them. The
    Chamber's data service, data.dekamer.be, is paced with them: one operator, one pause."""
    host = host.lower().removeprefix("www.")
    return "dekamer.be" if host in ("dekamer.be", "lachambre.be", "data.dekamer.be") else host


@dataclass
class FetchPolicy:
    allowed_hosts: tuple[str, ...]
    max_bytes: int
    timeout: float
    min_interval: float
    user_agent: str
    require_https: bool = True  # also restricts to the default port; tests against a local server switch it off
    deadline: float = 120.0  # wall-clock limit for one response body
    sleep: callable = time.sleep
    clock: callable = time.monotonic
    _last: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @classmethod
    def from_settings(cls) -> "FetchPolicy":
        return cls(
            allowed_hosts=tuple(settings.SOURCE_FETCH_HOSTS),
            max_bytes=settings.SOURCE_FETCH_MAX_BYTES,
            timeout=settings.SOURCE_FETCH_TIMEOUT,
            min_interval=settings.SOURCE_FETCH_MIN_INTERVAL,
            user_agent=settings.SOURCE_USER_AGENT,
        )

    def check(self, url: str) -> str:
        try:
            parsed = urlparse(url)
            port = parsed.port
        except ValueError as exc:
            raise FetchError(f"{url}: not a valid URL ({exc})") from exc
        if parsed.scheme not in ("http", "https"):
            raise FetchError(f"{url}: unsupported scheme {parsed.scheme!r}")
        if self.require_https and parsed.scheme != "https":
            raise FetchError(f"{url}: only https is allowed")
        if self.require_https and port not in (None, 443):
            raise FetchError(f"{url}: only the default https port is allowed")
        host = (parsed.hostname or "").lower()
        if host not in self.allowed_hosts:
            raise FetchError(f"{url}: host {host!r} is not on the allowlist")
        return host

    def wait_turn(self, host: str) -> None:
        key = site_key(host)
        with self._lock:
            last = self._last.get(key)
            if last is not None:
                remaining = self.min_interval - (self.clock() - last)
                if remaining > 0:
                    self.sleep(remaining)
            self._last[key] = self.clock()


@dataclass
class Fetched:
    body: bytes
    content_type: str
    charset: str | None
    final_url: str


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, policy: FetchPolicy):
        self.policy = policy

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            host = self.policy.check(newurl)
        except FetchError as exc:
            raise FetchError(f"redirect refused: {exc}") from exc
        self.policy.wait_turn(host)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str, policy: FetchPolicy | None = None) -> Fetched:
    policy = policy or FetchPolicy.from_settings()
    host = policy.check(url)
    policy.wait_turn(host)
    opener = urllib.request.build_opener(_CheckedRedirects(policy))
    request = urllib.request.Request(url, headers={"User-Agent": policy.user_agent, "Accept": "text/html,application/pdf,*/*;q=0.5"})
    started = policy.clock()
    try:
        with opener.open(request, timeout=policy.timeout) as resp:
            declared = resp.headers.get("Content-Length")
            declared = int(declared) if declared and declared.isdigit() else None
            if declared is not None and declared > policy.max_bytes:
                raise FetchTooLarge(f"{url}: response of {declared} bytes exceeds the limit of {policy.max_bytes}")
            chunks, total = [], 0
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > policy.max_bytes:
                    raise FetchTooLarge(f"{url}: response exceeds the limit of {policy.max_bytes} bytes; aborted")
                if policy.clock() - started > policy.deadline:
                    raise FetchError(f"{url}: download took longer than {policy.deadline:.0f} s; aborted")
                chunks.append(chunk)
            if declared is not None and total != declared:
                raise FetchError(f"{url}: incomplete response, {total} of {declared} bytes received")
            return Fetched(
                body=b"".join(chunks),
                content_type=resp.headers.get_content_type() or "",
                charset=resp.headers.get_content_charset(),
                final_url=resp.geturl(),
            )
    except FetchError:
        raise
    except urllib.error.HTTPError as exc:
        raise FetchError(f"{url}: HTTP {exc.code} {exc.reason}", status=exc.code) from exc
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as exc:
        raise FetchError(f"{url}: {type(exc).__name__}: {exc}") from exc
