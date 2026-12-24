"""Host policy: where we may fetch from (settings.SOURCE_FETCH_HOSTS) and where the interface may link to."""
from urllib.parse import urlparse

# Official parliamentary sites a reader may be sent to. Links are never fetched unless the host is also a fetch host.
LINK_HOSTS = frozenset(
    {"www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be", "www.senate.be", "senate.be", "www.senaat.be"}
)


def is_safe_link(url: str) -> bool:
    """True only for absolute https URLs on an approved official host (templates use this for every outbound href)."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme == "https" and (parsed.hostname or "").lower() in LINK_HOSTS
