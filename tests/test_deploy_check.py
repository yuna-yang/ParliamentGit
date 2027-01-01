"""`manage.py deploy_check`: the site is called ready only when nothing required is missing.

The checks are ordinary Django system checks (reader/readiness.py). Most tests call one check with a database named,
as the command does; the tests of a deployment in which everything is present need PostgreSQL (production's
database) and run in CI.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest import mock, skipUnless

from django.core import checks
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from reader import readiness
from reader.management.commands import deploy_check
from sources import archive
from sources.models import Dossier, RefreshRun, SourceSnapshot

from . import search_builder as make

POSTGRES = connection.vendor == "postgresql"
needs_postgres = skipUnless(POSTGRES, "needs PostgreSQL, the production database; runs in CI, where the tests use PostgreSQL 16")
DB = ["default"]
PUBLIC = dict(HTTPS=True, SITE_URL="https://wetten.example", ALLOWED_HOSTS=["wetten.example"],
              REFRESH_CHECKIN_URL="https://checkin.example/ping/abc", SOURCE_CONTACT="editor@wetten.example",
              SITE_CONTACT="The editor, editor@wetten.example", SEARCH_ENGINES=True)


def ids(messages) -> list[str]:
    return [m.id for m in messages]


def completed_run(ended_days_ago: float, completed: bool = True) -> RefreshRun:
    end = timezone.now() - timedelta(days=ended_days_ago)
    return RefreshRun.objects.create(legislature=56, started_at=end - timedelta(hours=1), ended_at=end, alive_at=end,
                                     max_requests=600, completed=completed)


class ArchiveMixin:
    """A scratch archive folder; `stored` puts real bytes in it and returns their snapshot row."""

    def setUp(self):
        super().setUp()
        self.archive_dir = Path(tempfile.mkdtemp(prefix="deploycheck-"))
        self.addCleanup(shutil.rmtree, self.archive_dir, ignore_errors=True)
        override = override_settings(SOURCE_ARCHIVE_DIR=self.archive_dir)
        override.enable()
        self.addCleanup(override.disable)

    def stored(self, raw: bytes, url: str = "https://www.dekamer.be/flwb/html/56/N/56K0001.html") -> SourceSnapshot:
        archive.store(raw)
        digest = archive.sha256_hex(raw)
        return SourceSnapshot.objects.create(url=url, kind="dossier-fiche", sha256=digest, content_sha256=digest, retrieved_at=timezone.now(),
                                             byte_length=len(raw), origin="live")


class WithoutADatabaseTests(SimpleTestCase):
    def test_no_check_reports_anything_when_no_database_is_named(self):
        # `manage.py check --deploy` (CI, and the documented command) names no database: it must stay as it was.
        for check in readiness.CHECKS:
            with self.subTest(check=check.__name__):
                self.assertEqual(check(app_configs=None, databases=None), [])

    def test_the_checks_are_registered_as_deployment_checks_with_their_tag(self):
        registered = checks.registry.registry.get_checks(include_deployment_checks=True)
        ordinary = checks.registry.registry.get_checks(include_deployment_checks=False)
        for check in readiness.CHECKS:
            self.assertIn(check, registered)
            self.assertNotIn(check, ordinary, "a readiness check must not run at every start of the development server")
            self.assertIn(readiness.TAG, check.tags)


class SettingsTests(SimpleTestCase):
    def test_public_mode_off_is_refused(self):
        with override_settings(**{**PUBLIC, "HTTPS": False}):
            found = readiness.check_settings(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E001"])
        self.assertIn("DJANGO_HTTPS=1", found[0].hint)

    def test_site_address_that_the_application_would_refuse_as_host(self):
        with override_settings(**{**PUBLIC, "ALLOWED_HOSTS": ["localhost"]}):
            found = readiness.check_settings(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E010"])
        self.assertIn("wetten.example", found[0].msg)
        self.assertIn("DJANGO_ALLOWED_HOSTS", found[0].hint)

    def test_no_check_in_address_is_refused(self):
        with override_settings(**{**PUBLIC, "REFRESH_CHECKIN_URL": ""}):
            found = readiness.check_settings(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E009"])
        self.assertIn("REFRESH_CHECKIN_URL", found[0].hint)

    def test_open_choices_of_the_owner_are_notes_and_do_not_refuse(self):
        with override_settings(**{**PUBLIC, "SOURCE_CONTACT": "", "SITE_CONTACT": "", "SEARCH_ENGINES": False}):
            found = readiness.check_settings(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.I001", "readiness.I002", "readiness.I003"])
        self.assertTrue(all(m.level == checks.INFO for m in found))
        self.assertIn("without a contact address", found[0].msg)
        self.assertIn("report form is closed", found[1].msg)
        self.assertIn("Search engines", found[2].msg)

    def test_everything_set(self):
        with override_settings(**PUBLIC):
            self.assertEqual(readiness.check_settings(app_configs=None, databases=DB), [])


class DatabaseKindTests(TestCase):
    @skipUnless(not POSTGRES, "on PostgreSQL there is nothing to refuse")
    def test_another_database_than_postgresql_is_refused(self):
        found = readiness.check_database(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E002"])
        self.assertIn(connection.vendor, found[0].msg)

    @needs_postgres
    def test_postgresql_is_accepted(self):
        self.assertEqual(readiness.check_database(app_configs=None, databases=DB), [])


class MigrationTests(TestCase):
    def test_applied_migrations_report_nothing(self):
        self.assertEqual(readiness.check_migrations(app_configs=None, databases=DB), [])

    def test_an_unapplied_migration_is_refused_and_named(self):
        recorder = MigrationRecorder(connection)
        app, name = sorted(key for key in recorder.applied_migrations() if key[0] == "corrections")[-1]
        recorder.record_unapplied(app, name)  # the row comes back when the test's transaction ends
        found = readiness.check_migrations(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E003"])
        self.assertIn(f"{app}.{name}", found[0].msg)
        self.assertIn("migrate", found[0].hint)
        self.assertIn("were not looked at", found[0].hint, "the owner must know that the list of reasons is not complete yet")


class BeforeTheMigrationsTests(SimpleTestCase):
    """While a migration waits, the checks that read the tables report nothing and ask the database nothing: the
    table or column they need may not exist yet, and E003 is the reason to give (a SimpleTestCase fails on any
    query)."""

    def test_the_later_checks_wait_for_the_migrations(self):
        with mock.patch.object(readiness, "waiting_migrations", return_value=["sources.0001_initial"]):
            for check in (readiness.check_data, readiness.check_derived, readiness.check_refresh):
                with self.subTest(check=check.__name__):
                    self.assertEqual(check(app_configs=None, databases=DB), [])

    def test_a_database_without_any_table_is_refused_with_the_reason_and_no_traceback(self):
        # The command as it is run, on a database no migration was applied to (found in review, 2026-12-26: it
        # ended with "no such table: sources_dossier" before it printed a finding).
        tmp = Path(tempfile.mkdtemp(prefix="emptydb-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        env = {**os.environ, "DATABASE_URL": f"sqlite:///{(tmp / 'empty.sqlite3').as_posix()}", "SOURCE_ARCHIVE_DIR": str(tmp)}
        done = subprocess.run([sys.executable, "manage.py", "deploy_check"], cwd=Path(__file__).resolve().parent.parent, env=env,
                              capture_output=True, text=True, encoding="utf8", errors="replace", timeout=300)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("readiness.E003", done.stderr)
        self.assertIn("import migrate", done.stderr)
        self.assertNotIn("Ready", done.stdout)


class DataTests(ArchiveMixin, TestCase):
    def test_an_empty_database_is_refused(self):
        found = readiness.check_data(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E004"])

    def test_snapshots_with_their_files_report_nothing(self):
        page = self.stored(b"<html>page one</html>")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=page)
        self.assertEqual(readiness.check_data(app_configs=None, databases=DB), [])

    def test_a_snapshot_without_its_file_is_refused_and_named(self):
        make.dossier(1, "Wetsvoorstel zonder bestand")  # the builder writes no file: the database moved, the archive did not
        found = readiness.check_data(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E005"])
        self.assertIn(SourceSnapshot.objects.get().sha256, found[0].msg)
        self.assertIn(str(self.archive_dir), found[0].msg)

    def test_a_file_that_was_altered_is_refused(self):
        page = self.stored(b"<html>page one</html>")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=page)
        path = archive.archive_path(page.sha256)
        path.chmod(0o644)
        path.write_bytes(b"something else")
        found = readiness.check_data(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E005"])
        self.assertIn("does not match its digest", found[0].msg)

    def many_stored(self) -> list[SourceSnapshot]:
        first = self.stored(b"oldest", url="https://www.dekamer.be/a")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=first)
        return [first] + [self.stored(f"copy {n}".encode(), url=f"https://www.dekamer.be/{n}") for n in range(readiness.ARCHIVE_SAMPLE * 2 + 3)]

    def test_the_content_of_the_newest_and_the_oldest_is_read_not_of_all(self):
        self.many_stored()
        with mock.patch.object(readiness.archive, "load", wraps=archive.load) as load:
            self.assertEqual(readiness.check_data(app_configs=None, databases=DB), [])
        self.assertEqual(load.call_count, readiness.ARCHIVE_SAMPLE * 2)

    def test_a_file_missing_anywhere_is_found_and_counted(self):
        # A partly copied archive: the rows in the middle are the ones a sample of both ends does not reach.
        rows = self.many_stored()
        middle = rows[len(rows) // 2]
        path = archive.archive_path(middle.sha256)
        path.chmod(0o644)
        path.unlink()
        found = readiness.check_data(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E005"])
        self.assertIn(f"1 of {len(rows)} stored copies", found[0].msg)
        self.assertIn(middle.sha256, found[0].msg)
        self.assertIn("Bringing the data over", found[0].hint)


class DerivedDataTests(TestCase):
    def test_comparisons_waiting_for_their_count_are_refused(self):
        make.dossier(1, "Wetsvoorstel een")
        figures = [{"key": "compared", "text": "", "value": 7}, {"key": "waiting", "text": "", "value": 3}]
        with mock.patch.object(readiness, "coverage", return_value=figures) as coverage:
            found = readiness.check_derived(app_configs=None, databases=DB)
        coverage.assert_called_once_with(56)
        self.assertIn("readiness.E007", ids(found))
        waiting = next(m for m in found if m.id == "readiness.E007")
        self.assertIn("3 comparison", waiting.msg)
        self.assertIn("build_change_summary 56", waiting.hint)

    def test_nothing_waiting_reports_nothing_about_counts(self):
        make.dossier(1, "Wetsvoorstel een")
        self.assertNotIn("readiness.E007", ids(readiness.check_derived(app_configs=None, databases=DB)))

    @needs_postgres
    def test_texts_missing_from_the_search_index_are_refused_with_their_number(self):
        d = make.dossier(1, "Wetsvoorstel een")
        make.text(d, "001", [("nl", "Een paragraaf over pensioenen.")], index=False)
        found = readiness.check_derived(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E006"])
        self.assertIn("1 of 1 stored texts", found[0].msg)
        self.assertIn("build_search_index", found[0].hint)

    @needs_postgres
    def test_an_indexed_text_reports_nothing(self):
        d = make.dossier(1, "Wetsvoorstel een")
        make.text(d, "001", [("nl", "Een paragraaf over pensioenen.")])
        self.assertEqual(readiness.check_derived(app_configs=None, databases=DB), [])

    @skipUnless(not POSTGRES, "on PostgreSQL the index is looked at")
    def test_without_postgresql_the_index_is_not_reported_twice(self):
        d = make.dossier(1, "Wetsvoorstel een")
        make.text(d, "001", [("nl", "Een paragraaf over pensioenen.")], index=False)
        self.assertEqual(readiness.check_derived(app_configs=None, databases=DB), [], "the database kind is the one error (E002)")


class RefreshTests(TestCase):
    def test_no_run_at_all_is_refused(self):
        found = readiness.check_refresh(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E008"])
        self.assertIn("no refresh run has completed", found[0].msg)
        self.assertIn("refresh", found[0].hint)

    def test_a_run_that_completed_yesterday_is_accepted(self):
        completed_run(1)
        self.assertEqual(readiness.check_refresh(app_configs=None, databases=DB), [])

    def test_a_run_that_completed_too_long_ago_is_refused_with_its_day(self):
        run = completed_run(3)
        found = readiness.check_refresh(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E008"])
        self.assertIn(f"{run.ended_at:%Y-%m-%d %H:%M}", found[0].msg)
        self.assertIn("2 days", found[0].msg)

    def test_the_number_of_days_is_a_setting(self):
        completed_run(3)
        with override_settings(DEPLOY_CHECK_REFRESH_DAYS=4):
            self.assertEqual(readiness.check_refresh(app_configs=None, databases=DB), [])

    def test_a_run_that_did_not_complete_does_not_count(self):
        completed_run(0.1, completed=False)
        self.assertEqual(ids(readiness.check_refresh(app_configs=None, databases=DB)), ["readiness.E008"])

    def test_a_run_left_open_is_said(self):
        completed_run(3)
        start = timezone.now() - timedelta(hours=30)
        RefreshRun.objects.create(legislature=56, started_at=start, alive_at=start, max_requests=600)
        found = readiness.check_refresh(app_configs=None, databases=DB)
        self.assertEqual(ids(found), ["readiness.E008"])
        self.assertIn("--clear-stale-lock", found[0].hint)


class ReadyLineTests(SimpleTestCase):
    def test_it_says_what_was_looked_at_and_names_the_full_check(self):
        # The content of ten files is compared, not of all: the line the owner reads every week must not say more.
        self.assertTrue(deploy_check.READY.startswith("Ready: "))
        self.assertIn("every stored copy has its file", deploy_check.READY)
        self.assertIn(f"the {readiness.ARCHIVE_SAMPLE} oldest and the {readiness.ARCHIVE_SAMPLE} newest", deploy_check.READY)
        self.assertIn("restore.sh verify-archive", deploy_check.READY)

    def test_the_step_it_does_not_look_at_is_named_as_optional(self):
        # Since work item 29 a deployment has one more command to run after the data is loaded. It is the owner's
        # choice and the site works without it, so the check names it and does not ask whether it ran.
        self.assertTrue(deploy_check.NOT_LOOKED_AT.startswith("Not looked at: "))
        self.assertIn("import cross_check <legislature>", deploy_check.NOT_LOOKED_AT)
        self.assertIn("optional", deploy_check.NOT_LOOKED_AT)
        self.assertIn("makes no request", deploy_check.NOT_LOOKED_AT)
        self.assertNotIn("cross", deploy_check.READY, "the line that says ready must not seem to cover it")

    def test_the_votes_are_named_as_a_step_it_does_not_look_at_and_as_one_that_asks_the_site(self):
        # Work item 25: reading the votes is optional as well, but unlike the cross-check it makes requests, so the
        # line must not let "makes no request" cover it, and it names the dry run, which asks nothing.
        line = deploy_check.NOT_LOOKED_AT
        self.assertIn("import_votes <legislature> --dry-run", line)
        about = line[line.index("Nor whether the votes"):]
        self.assertIn("optional", about)
        self.assertIn("one request per 5 seconds", about)
        self.assertNotIn("makes no request", about)
        self.assertLess(line.index("makes no request"), line.index("Nor whether the votes"))
        self.assertNotIn("vote", deploy_check.READY, "the line that says ready must not seem to cover it")
        from django.core.management import get_commands
        self.assertIn("import_votes", get_commands(), "the line names a command that does not exist")

    def test_the_discussion_of_the_articles_is_named_as_a_step_it_does_not_look_at(self):
        # Work item 28: read_discussion asks nothing; import_reports asks the site, so its part names the pace and the dry run.
        line = deploy_check.NOT_LOOKED_AT
        about = line[line.index("Nor whether the discussion"):]
        self.assertIn("read_discussion <legislature> asks nothing of the site", about)
        self.assertIn("import_reports <legislature> --dry-run", about)
        self.assertIn("one request per 5 seconds", about)
        self.assertNotIn("discussion", deploy_check.READY)
        from django.core.management import get_commands
        self.assertTrue({"import_reports", "read_discussion"} <= set(get_commands()))

    def test_the_person_lookup_is_named_as_a_step_it_does_not_look_at(self):
        # Work item 26: read_register asks the data service, match_names asks nothing.
        line = deploy_check.NOT_LOOKED_AT
        about = line[line.index("Nor whether the person lookup"):]
        self.assertIn("read_register <legislature> asks the Chamber's data service", about)
        self.assertIn("one request per 5 seconds", about)
        self.assertIn("match_names <legislature> asks nothing", about)
        self.assertNotIn("person", deploy_check.READY)
        from django.core.management import get_commands
        self.assertTrue({"read_register", "match_names"} <= set(get_commands()))


class CommandTests(ArchiveMixin, TestCase):
    def run_command(self) -> tuple[str, str]:
        out, err = StringIO(), StringIO()
        call_command("deploy_check", stdout=out, stderr=err)
        return out.getvalue(), err.getvalue()

    def test_a_local_trial_is_not_ready_and_every_reason_is_listed(self):
        with self.assertRaises(SystemCheckError) as caught:
            self.run_command()
        text = str(caught.exception)
        for wanted in ("readiness.E001", "readiness.E004", "readiness.E008", "readiness.E009", "security.W008"):
            self.assertIn(wanted, text)
        self.assertNotIn("Ready", text)

    @needs_postgres
    def test_a_complete_deployment_is_ready_and_the_notes_are_printed(self):
        page = self.stored(b"<html>page one</html>")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=page)
        completed_run(0.5)
        public = {**PUBLIC, "SOURCE_CONTACT": "", "DEBUG": False, "SECURE_SSL_REDIRECT": True, "SECURE_HSTS_SECONDS": 3600,
                  "SESSION_COOKIE_SECURE": True, "CSRF_COOKIE_SECURE": True,
                  "SECRET_KEY": "0123456789-0123456789-0123456789-0123456789-0123456789-abcdefghijklmnopqrstuvwxyz"}
        with override_settings(**public):
            out, err = self.run_command()
        self.assertIn(deploy_check.READY, out)
        self.assertIn(deploy_check.NOT_LOOKED_AT, out)
        self.assertIn("readiness.I001", err)
        self.assertNotIn("readiness.E", err)

    @needs_postgres
    def test_a_warning_of_the_framework_refuses_when_nothing_else_does(self):
        page = self.stored(b"<html>page one</html>")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=page)
        completed_run(0.5)
        public = {**PUBLIC, "DEBUG": False, "SECURE_SSL_REDIRECT": True, "SECURE_HSTS_SECONDS": 0, "SESSION_COOKIE_SECURE": True,
                  "CSRF_COOKIE_SECURE": True, "SECRET_KEY": "0123456789-0123456789-0123456789-0123456789-0123456789-abcdefghijklmnopqrstuvwxyz"}
        with override_settings(**public), self.assertRaises(SystemCheckError) as caught:
            self.run_command()
        self.assertIn("security.W004", str(caught.exception))
        self.assertNotIn("readiness.E", str(caught.exception))

    @needs_postgres
    def test_one_missing_piece_is_enough_to_refuse(self):
        page = self.stored(b"<html>page one</html>")
        Dossier.objects.create(jurisdiction="BE", chamber="K", legislature=56, number="1", title="x", latest_snapshot=page)
        public = {**PUBLIC, "DEBUG": False, "SECURE_SSL_REDIRECT": True, "SECURE_HSTS_SECONDS": 3600, "SESSION_COOKIE_SECURE": True,
                  "CSRF_COOKIE_SECURE": True, "SECRET_KEY": "0123456789-0123456789-0123456789-0123456789-0123456789-abcdefghijklmnopqrstuvwxyz"}
        with override_settings(**public), self.assertRaises(SystemCheckError) as caught:
            self.run_command()  # no refresh run
        self.assertIn("readiness.E008", str(caught.exception))
        self.assertEqual(str(caught.exception).count("readiness.E"), 1)
