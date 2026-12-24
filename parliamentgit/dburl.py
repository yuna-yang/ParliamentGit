"""Parse DATABASE_URL into a Django DATABASES entry.

Only PostgreSQL (production) and SQLite (explicit local tests) are accepted. A missing or unsupported value is an
error; there is deliberately no fallback database.
"""
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured


def parse_database_url(url: str | None, base_dir: Path) -> dict:
    if not url:
        raise ImproperlyConfigured(
            "DATABASE_URL is not set. Use postgres://user:pass@host:5432/name, or sqlite:///path for local tests."
        )
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme in ("postgres", "postgresql"):
        name = parsed.path.lstrip("/")
        if not parsed.hostname or not name:
            raise ImproperlyConfigured("DATABASE_URL for PostgreSQL needs a host and a database name.")
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(name),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname,
            "PORT": str(parsed.port or 5432),
        }
    if scheme == "sqlite":
        raw = unquote(parsed.path)[1:]  # drop the single leading slash of the URL path
        if not raw:
            raise ImproperlyConfigured("DATABASE_URL for SQLite needs a path, e.g. sqlite:///db.sqlite3.")
        if raw == ":memory:":
            return {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
        path = Path(raw)
        if not path.is_absolute():
            path = base_dir / path
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": str(path)}
    raise ImproperlyConfigured(f"Unsupported DATABASE_URL scheme {scheme!r}; use postgres or sqlite.")
