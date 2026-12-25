import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .dburl import parse_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required.")
    return value


def _flag(name: str) -> bool:
    value = os.environ.get(name, "0").strip()
    if value not in ("0", "1"):
        raise ImproperlyConfigured(f"Environment variable {name} must be 0 or 1, got {value!r}.")
    return value == "1"


SECRET_KEY = _required("DJANGO_SECRET_KEY")
DEBUG = _flag("DJANGO_DEBUG")
# DJANGO_HTTPS=1 for any public deployment: redirects to https, HSTS, secure cookies, and a real secret is required.
HTTPS = _flag("DJANGO_HTTPS")
if HTTPS and (SECRET_KEY in ("change-me", "dev-only") or len(SECRET_KEY) < 50):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a random value of at least 50 characters when DJANGO_HTTPS=1.")
if HTTPS and DEBUG:
    raise ImproperlyConfigured("DJANGO_DEBUG=1 is not allowed together with DJANGO_HTTPS=1.")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "sources",
    "proceedings",
    "legislation",
    "reader",
    "releases",
    "corrections",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "reader.middleware.ContentSecurityPolicyMiddleware",
]

ROOT_URLCONF = "parliamentgit.urls"
WSGI_APPLICATION = "parliamentgit.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {"default": parse_database_url(os.environ.get("DATABASE_URL"), BASE_DIR)}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG and HTTPS
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Sub-domain and preload HSTS commit a whole domain for years; that is the deployer's decision, not a default.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
if HTTPS:
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]  # the container healthcheck speaks plain http on localhost
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # set by the reverse proxy in docker-compose.yml
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# Raw source bytes are archived here, one file per SHA-256 digest. Never inside a web-served directory.
SOURCE_ARCHIVE_DIR = Path(os.environ.get("SOURCE_ARCHIVE_DIR", BASE_DIR / "var" / "archive")).resolve()

# Hosts we may FETCH from (HTTPS only). Hosts the interface may LINK to are listed in sources.hosts.
SOURCE_FETCH_HOSTS = ("www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be")
SOURCE_FETCH_MAX_BYTES = 8 * 1024 * 1024  # plenary reports reach 1.8 MB (55 PLEN 304)
SOURCE_FETCH_TIMEOUT = 30
SOURCE_FETCH_MIN_INTERVAL = 5.0  # Crawl-delay in dekamer.be/robots.txt, read 2026-12-24; re-read it before bulk work
_contact = os.environ.get("SOURCE_CONTACT", "").strip()
SOURCE_USER_AGENT = "ParliamentGitBot/0.2 (research prototype; one request per 5 s" + (f"; contact {_contact})" if _contact else ")")

# Reports from readers accepted per hour for the whole site (no reader is identified, so there is no limit per person).
def _whole_number(name: str, default: str, least: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be a whole number") from exc
    if value < least:
        raise ImproperlyConfigured(f"{name} must be at least {least}")
    return value


REPORTS_PER_HOUR = _whole_number("REPORTS_PER_HOUR", "20", 0)
# Who receives readers' reports and answers for them, as shown on the form (a name and an address a reader can write to).
# Empty = the form is closed: no report is collected when the reader cannot be told who gets it.
SITE_CONTACT = os.environ.get("SITE_CONTACT", "").strip()
# Days after which a reply address is erased even if the report is not settled, and after which a settled report is deleted.
# Both are stated on the form; `manage.py purge_reports` (daily) carries them out.
REPORT_CONTACT_DAYS = _whole_number("REPORT_CONTACT_DAYS", "90", 1)
REPORT_KEEP_DAYS = _whole_number("REPORT_KEEP_DAYS", "730", 1)
if REPORT_KEEP_DAYS < REPORT_CONTACT_DAYS:
    raise ImproperlyConfigured("REPORT_KEEP_DAYS must not be shorter than REPORT_CONTACT_DAYS")
# The only cookie a reader gets is the one protecting the report form; it ends with the browser session.
CSRF_COOKIE_AGE = None


# The scheduled refresh (manage.py refresh, see docs/DEPLOYMENT.md "Nightly refresh"). The most requests one run may
# make, pages and PDFs together: 600 at one request per 5 seconds is 50 minutes, about an hour with the answers.
REFRESH_MAX_REQUESTS = _whole_number("REFRESH_MAX_REQUESTS", "600", 1)


def refresh_checkin_url(value: str) -> str:
    """The address of a check-in monitor that hears when a refresh starts, ends or fails. Empty = nothing is sent.
    It must be https and must not be a host sources are fetched from (see sources.checkin)."""
    from sources.checkin import checked_url

    try:
        return checked_url(value, SOURCE_FETCH_HOSTS)
    except ValueError as exc:
        raise ImproperlyConfigured(f"REFRESH_CHECKIN_URL is refused: {exc}.") from exc


REFRESH_CHECKIN_URL = refresh_checkin_url(os.environ.get("REFRESH_CHECKIN_URL", ""))


def data_licence(name: str, url: str) -> tuple[str, str]:
    """The licence of this site's own compilation of the data, as the publisher chose it. Empty = not chosen yet:
    the downloads page then says so. The official documents themselves are official acts and carry no copyright."""
    name, url = name.strip(), url.strip()
    if url and not name:
        raise ImproperlyConfigured("DATA_LICENCE_URL is set without DATA_LICENCE_NAME; name the licence the address belongs to.")
    if url and not url.startswith("https://"):
        raise ImproperlyConfigured(f"DATA_LICENCE_URL must be an https:// address, got {url!r}.")
    return name, url


DATA_LICENCE_NAME, DATA_LICENCE_URL = data_licence(os.environ.get("DATA_LICENCE_NAME", ""), os.environ.get("DATA_LICENCE_URL", ""))
