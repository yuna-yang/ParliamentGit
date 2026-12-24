"""Polite, bounded HTTP retrieval of official pages. Standard library only."""
from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

from django.conf import settings


class FetchError(RuntimeError):
    """Retrieval refused or failed; the message says why and for which URL."""


@dataclass
class FetchPolicy:
    allowed_hosts: tuple[str, ...]
    max_bytes: int
    timeout: float
    min_interval: float
    user_agent: str
    require_https: bool = True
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
        parsed = urlparse(url)
        if self.require_https and parsed.scheme != "https":
            raise FetchError(f"{url}: only https is allowed")
        if parsed.scheme not in ("http", "https"):
            raise FetchError(f"{url}: unsupported scheme {parsed.scheme!r}")
        host = (parsed.hostname or "").lower()
        if host not in self.allowed_hosts:
            raise FetchError(f"{url}: host {host!r} is not on the allowlist")
        return host

    def wait_turn(self, host: str) -> None:
        with self._lock:
            last = self._last.get(host)
            if last is not None:
                remaining = self.min_interval - (self.clock() - last)
                if remaining > 0:
                    self.sleep(remaining)
            self._last[host] = self.clock()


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
    request = urllib.request.Request(url, headers={"User-Agent": policy.user_agent, "Accept": "text/html,*/*;q=0.5"})
    try:
        with opener.open(request, timeout=policy.timeout) as resp:
            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > policy.max_bytes:
                raise FetchError(f"{url}: response of {declared} bytes exceeds the limit of {policy.max_bytes}")
            chunks, total = [], 0
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > policy.max_bytes:
                    raise FetchError(f"{url}: response exceeds the limit of {policy.max_bytes} bytes; aborted")
                chunks.append(chunk)
            return Fetched(
                body=b"".join(chunks),
                content_type=resp.headers.get_content_type() or "",
                charset=resp.headers.get_content_charset(),
                final_url=resp.geturl(),
            )
    except FetchError:
        raise
    except urllib.error.HTTPError as exc:
        raise FetchError(f"{url}: HTTP {exc.code} {exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"{url}: {exc}") from exc
