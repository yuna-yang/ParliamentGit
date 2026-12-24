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


SECRET_KEY = _required("DJANGO_SECRET_KEY")
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "sources",
    "reader",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "parliamentgit.urls"
WSGI_APPLICATION = "parliamentgit.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

DATABASES = {"default": parse_database_url(os.environ.get("DATABASE_URL"), BASE_DIR)}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "static/"

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

# Raw source bytes are archived here, one file per SHA-256 digest. Never inside a web-served directory.
SOURCE_ARCHIVE_DIR = Path(os.environ.get("SOURCE_ARCHIVE_DIR", BASE_DIR / "var" / "archive")).resolve()

# Hosts we may FETCH from (HTTPS only). Hosts we may LINK to in the interface are wider (see sources.hosts).
SOURCE_FETCH_HOSTS = ("www.dekamer.be", "dekamer.be", "www.lachambre.be", "lachambre.be")
SOURCE_FETCH_MAX_BYTES = 5 * 1024 * 1024
SOURCE_FETCH_TIMEOUT = 20
SOURCE_FETCH_MIN_INTERVAL = 5.0  # robots.txt Crawl-delay for dekamer.be, verified 2026-12-24
SOURCE_USER_AGENT = "ParliamentGitBot/0.1 (research prototype; polite crawler; honours robots.txt)"
