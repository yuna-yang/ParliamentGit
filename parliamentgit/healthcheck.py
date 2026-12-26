"""The container's health check: does the web process answer a request as a reader's would arrive?

It asks the health endpoint on the container's own port under the name of the site (the host of SITE_URL), because a
deployment allows that host only: asked as 127.0.0.1 the application would answer 400 and the container would be
reported unhealthy for good. Without SITE_URL (a local trial) it asks as 127.0.0.1. Standard library only; it does
not load the settings. Run as: python -m parliamentgit.healthcheck
"""
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit


def host_header(site_url: str) -> str:
    return urlsplit(site_url).netloc or "127.0.0.1"


def healthy(base: str, site_url: str) -> bool:
    request = urllib.request.Request(f"{base}/healthz", headers={"Host": host_header(site_url)})
    try:
        with urllib.request.urlopen(request, timeout=4) as answer:  # noqa: S310 - a fixed local http address
            return answer.status == 200
    except (urllib.error.URLError, OSError):  # refused, timed out, or an error status: not healthy
        return False


if __name__ == "__main__":
    sys.exit(0 if healthy("http://127.0.0.1:8000", os.environ.get("SITE_URL", "")) else 1)
