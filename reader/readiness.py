"""Is this deployment ready to be public? The site's own checks in Django's check framework.

They are deployment checks (they run with `--deploy` only) and they report nothing unless a database is named, which
is Django's rule for checks that query. So `manage.py check --deploy` stays the check of the settings it was, and
`manage.py deploy_check` (which names the default database and lets warnings fail) is the question "is it ready?".

Error: something required is missing, with the command that provides it. Info: a choice the owner has not made and
that the application works without; it is printed and refuses nothing.
"""
from __future__ import annotations

import os
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.core.checks import Error, Info, register
from django.db import DEFAULT_DB_ALIAS, connections
from django.db.migrations.executor import MigrationExecutor
from django.http.request import validate_host
from django.utils import timezone

from legislation.models import DocumentText
from legislation.searchindex import not_indexed
from sources import archive
from sources.models import Dossier, RefreshRun, SourceSnapshot

from .changes import coverage

TAG = "readiness"
# Every snapshot row must have its file; of this many of the oldest and of the newest rows the content is read and
# compared with its digest. That tells an archive that was not copied, was copied in part or is another one from
# the right one without reading a gigabyte at every check. An altered file elsewhere is found by
# `restore.sh verify-archive`, which reads every file.
ARCHIVE_SAMPLE = 5


def _asked(databases) -> bool:
    return bool(databases) and DEFAULT_DB_ALIAS in databases


def check_settings(app_configs, databases=None, **kwargs):
    if not _asked(databases):
        return []
    found = []
    if not settings.HTTPS:
        found.append(Error("Public mode is off: pages are served without the redirect to https, secure cookies and HSTS.",
                           hint="Set DJANGO_HTTPS=1 in .env, then: docker compose up -d --wait.", id="readiness.E001"))
    host = urlsplit(settings.SITE_URL).hostname or ""
    if host and not validate_host(host, settings.ALLOWED_HOSTS):
        found.append(Error(f"SITE_URL names the host {host}, which the application would refuse: it is not in the list of allowed hosts.",
                           hint=f"Add {host} to DJANGO_ALLOWED_HOSTS in .env.", id="readiness.E010"))
    if not settings.REFRESH_CHECKIN_URL:
        found.append(Error("No check-in address is set: a nightly refresh that fails, or that stops running, would tell nobody.",
                           hint="Create a check for this job at a check-in monitor and set REFRESH_CHECKIN_URL in .env "
                                "(docs/DEPLOYMENT.md, \"Check-in monitor\").", id="readiness.E009"))
    if not settings.SOURCE_CONTACT:
        found.append(Info("Requests to the Chamber's site are sent without a contact address in the User-Agent "
                          f"(it reads: {settings.SOURCE_USER_AGENT}).",
                          hint="The owner's choice: set SOURCE_CONTACT in .env to an address the site's operators can write to.",
                          id="readiness.I001"))
    if not settings.SITE_CONTACT:
        found.append(Info("The report form is closed: no name and address of the person who answers for the site is set.",
                          hint="Set SITE_CONTACT in .env to open the form at /report/.", id="readiness.I002"))
    if not settings.SEARCH_ENGINES:
        found.append(Info("Search engines are asked not to list this site.",
                          hint="The owner's choice: set SEARCH_ENGINES=1 in .env when the trial ends (docs/DEPLOYMENT.md, "
                               "\"Letting search engines in\").", id="readiness.I003"))
    return found


def check_database(app_configs, databases=None, **kwargs):
    if not _asked(databases):
        return []
    vendor = connections[DEFAULT_DB_ALIAS].vendor
    if vendor != "postgresql":
        return [Error(f"The database is {vendor}, not PostgreSQL: there is no search index and no trigger that protects the stored copies.",
                      hint="Set DATABASE_URL to the PostgreSQL of the deployment.", id="readiness.E002")]
    return []


def waiting_migrations() -> list[str]:
    """The migrations of the running code that this database has not applied, as app.name."""
    executor = MigrationExecutor(connections[DEFAULT_DB_ALIAS])
    return [f"{migration.app_label}.{migration.name}" for migration, _ in executor.migration_plan(executor.loader.graph.leaf_nodes())]


def check_migrations(app_configs, databases=None, **kwargs):
    if not _asked(databases):
        return []
    waiting = waiting_migrations()
    if waiting:
        more = f" and {len(waiting) - 5} more" if len(waiting) > 5 else ""
        return [Error(f"{len(waiting)} migration(s) are not applied: {', '.join(waiting[:5])}{more}.",
                      hint="Run: docker compose run --rm import migrate. The data, the search index, the "
                           "paragraph counts and the refresh were not looked at: those checks read tables "
                           "and columns that a migration may still have to make. Run this command again afterwards.",
                      id="readiness.E003")]
    return []


def _tables_ready(databases) -> bool:
    """Whether a check that reads the site's tables may run: a database was named and no migration waits. While
    one waits the table or column may not exist; check_migrations reports it (E003) and says the rest waits."""
    return _asked(databases) and not waiting_migrations()


ARCHIVE_HINT = ("Copy the archive that belongs to this database into the archive volume (docs/DEPLOYMENT.md, "
                "\"Bringing the data over\"), or bring both back from a backup (\"Restoring for real\").")


def check_data(app_configs, databases=None, **kwargs):
    if not _tables_ready(databases):
        return []
    if not Dossier.objects.exists():
        return [Error("The database holds no dossier: the site would be empty.",
                      hint="Bring the data in (docs/DEPLOYMENT.md, \"Bringing the data over\").", id="readiness.E004")]
    # Every row has its file: one look at the file system per row, no file is read.
    root = str(settings.SOURCE_ARCHIVE_DIR)
    total, missing = 0, []
    for digest in SourceSnapshot.objects.order_by().values_list("sha256", flat=True).distinct().iterator():
        total += 1
        if not os.path.isfile(os.path.join(root, digest[:2], digest)):
            missing.append(digest)
    if missing:
        return [Error(f"{len(missing)} of {total} stored copies have no file in the archive in {root}; the first is {missing[0]}.",
                      hint=ARCHIVE_HINT, id="readiness.E005")]
    # The content of the oldest and the newest, compared with the digest.
    rows = SourceSnapshot.objects.order_by("id")
    sample = {row.pk: row for row in [*rows[:ARCHIVE_SAMPLE], *rows.reverse()[:ARCHIVE_SAMPLE]]}
    for row in sample.values():
        try:
            archive.load(row.sha256)
        except archive.ArchiveError as exc:
            return [Error(f"The archive in {root} does not hold the stored copy {row.sha256} of {row.url}: {exc}.",
                          hint=ARCHIVE_HINT, id="readiness.E005")]
    return []


def check_derived(app_configs, databases=None, **kwargs):
    """What a command derives from the stored texts: the search index and the paragraph counts."""
    if not _tables_ready(databases):
        return []
    found = []
    if connections[DEFAULT_DB_ALIAS].vendor == "postgresql":  # elsewhere there is no index, and E002 says so
        missing, total = not_indexed().count(), DocumentText.objects.count()
        if missing:
            found.append(Error(f"{missing} of {total} stored texts are not in the search index: their paragraphs are not found by the search.",
                               hint="Run: docker compose run --rm import build_search_index", id="readiness.E006"))
    for legislature in Dossier.objects.order_by("legislature").values_list("legislature", flat=True).distinct():
        waiting = next(figure["value"] for figure in coverage(legislature) if figure["key"] == "waiting")
        if waiting:
            found.append(Error(f"{waiting} comparison(s) of legislature {legislature} wait for their paragraph counts: "
                               "their dossiers say that nothing was counted yet.",
                               hint=f"Run: docker compose run --rm import build_change_summary {legislature}", id="readiness.E007"))
    return found


def check_refresh(app_configs, databases=None, **kwargs):
    if not _tables_ready(databases):
        return []
    days = settings.DEPLOY_CHECK_REFRESH_DAYS
    last = RefreshRun.objects.filter(completed=True, ended_at__isnull=False).order_by("-ended_at").first()
    if last is not None and last.ended_at >= timezone.now() - timedelta(days=days):
        return []
    said = ("no refresh run has completed on this database" if last is None
            else f"the last completed refresh run ended on {last.ended_at:%Y-%m-%d %H:%M} UTC, more than {days} days ago")
    hint = ("Run one by hand (docker compose run --rm import refresh <legislature>) and enable the timer "
            "(docs/DEPLOYMENT.md, \"Installing the timer\"); the runs are listed on the review desk under \"Refresh runs\".")
    stale = RefreshRun.objects.filter(ended_at__isnull=True).first()
    if stale is not None:
        hint += (f" A run started on {stale.started_at:%Y-%m-%d %H:%M} UTC is still open: if nothing is running, it is a lock that a "
                 "killed run left, cleared with: refresh <legislature> --clear-stale-lock.")
    return [Error(f"The site does not follow the Chamber: {said}.", hint=hint, id="readiness.E008")]


CHECKS = (check_settings, check_database, check_migrations, check_data, check_derived, check_refresh)


def register_checks() -> None:
    for check in CHECKS:
        register(check, TAG, deploy=True)
