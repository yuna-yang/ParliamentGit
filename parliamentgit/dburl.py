"""Parse DATABASE_URL into a Django DATABASES entry.

Only PostgreSQL (production) and SQLite (explicit local tests) are accepted. A missing or unsupported value, or an
option this module does not pass on, is an error; nothing is silently dropped and there is no fallback database.
"""
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

_PG_OPTIONS = {"sslmode", "sslrootcert", "connect_timeout", "application_name"}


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
        options = dict(parse_qsl(parsed.query, keep_blank_values=True))
        unknown = sorted(set(options) - _PG_OPTIONS)
        if unknown:
            raise ImproperlyConfigured(f"DATABASE_URL option(s) {unknown} are not supported; allowed: {sorted(_PG_OPTIONS)}")
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(name),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname,
            "PORT": str(parsed.port or 5432),
            "OPTIONS": options,
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }
    if scheme == "sqlite":
        if parsed.query:
            raise ImproperlyConfigured("DATABASE_URL for SQLite takes no options.")
        raw = unquote(parsed.path)[1:]  # drop the single leading slash of the URL path
        if not raw:
            raise ImproperlyConfigured("DATABASE_URL for SQLite needs a path, e.g. sqlite:///db.sqlite3.")
        # A transaction takes the write lock when it begins, so a second writer (two import commands at once) waits its
        # turn instead of failing with "database is locked" when it first writes after reading.
        options = {"transaction_mode": "IMMEDIATE"}
        if raw == ":memory:":
            return {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:", "OPTIONS": options}
        path = Path(raw)
        if not path.is_absolute():
            path = base_dir / path
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": str(path), "OPTIONS": options}
    raise ImproperlyConfigured(f"Unsupported DATABASE_URL scheme {scheme!r}; use postgres or sqlite.")
