"""Host policy: where we may fetch from (settings.SOURCE_FETCH_HOSTS) and where the interface may link to."""
from urllib.parse import urlparse

# Official sites a reader may be sent to. A link host is never fetched unless it is also a fetch host: the Official
# Gazette site forbids robots on its text paths (robots.txt read 2026-12-24), so it is link-only.
LINK_HOSTS = frozenset(
    {"www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be", "www.senate.be", "senate.be", "www.senaat.be",
     "www.ejustice.just.fgov.be"}
)


def is_safe_link(url: str) -> bool:
    """True only for absolute https URLs on an approved official host (templates use this for every outbound href)."""
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        return False
    return parsed.scheme == "https" and port in (None, 443) and (parsed.hostname or "").lower() in LINK_HOSTS
