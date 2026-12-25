import json
import subprocess
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from parliamentgit.dburl import parse_database_url

BASE = Path(__file__).resolve().parent.parent


class DatabaseUrlTests(SimpleTestCase):
    def test_postgres(self):
        cfg = parse_database_url("postgres://u:p%40ss@db:5433/pg", BASE)
        self.assertEqual((cfg["HOST"], cfg["PORT"], cfg["NAME"], cfg["USER"], cfg["PASSWORD"]), ("db", "5433", "pg", "u", "p@ss"))

    def test_postgres_options_are_passed_or_refused_never_dropped(self):
        cfg = parse_database_url("postgres://u@db/pg?sslmode=require", BASE)
        self.assertEqual(cfg["OPTIONS"], {"sslmode": "require"})
        with self.assertRaisesMessage(ImproperlyConfigured, "target_session_attrs"):
            parse_database_url("postgres://u@db/pg?target_session_attrs=any", BASE)

    def test_sqlite_relative_and_memory(self):
        self.assertEqual(parse_database_url("sqlite:///x.db", BASE)["NAME"], str(BASE / "x.db"))
        self.assertEqual(parse_database_url("sqlite:///:memory:", BASE)["NAME"], ":memory:")
        for url in ("sqlite:///x.db", "sqlite:///:memory:"):  # two import commands at once wait for each other
            self.assertEqual(parse_database_url(url, BASE)["OPTIONS"], {"transaction_mode": "IMMEDIATE"})

    def test_missing_and_unsupported(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "DATABASE_URL is not set"):
            parse_database_url(None, BASE)
        with self.assertRaisesMessage(ImproperlyConfigured, "mysql"):
            parse_database_url("mysql://u@h/db", BASE)
        with self.assertRaises(ImproperlyConfigured):
            parse_database_url("postgres://u@/", BASE)

    def run_check(self, **env):
        base = {"PATH": "", "SYSTEMROOT": "C:/Windows", "DJANGO_SECRET_KEY": "x", "DATABASE_URL": "sqlite:///:memory:"}
        base.update(env)
        base = {k: v for k, v in base.items() if v is not None}
        return subprocess.run([sys.executable, "manage.py", "check"], cwd=BASE, env=base, capture_output=True, text=True)

    def test_application_refuses_to_start_without_database_url(self):
        proc = self.run_check(DATABASE_URL=None)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("DATABASE_URL", proc.stderr)

    def test_public_mode_refuses_a_placeholder_secret(self):
        proc = self.run_check(DJANGO_HTTPS="1", DJANGO_SECRET_KEY="change-me")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", proc.stderr)
        self.assertEqual(self.run_check().returncode, 0)


class WebServerTests(SimpleTestCase):
    """How the container starts the web process. The image is built and started by CI; this pins the one choice that
    decides whether a long download survives."""

    def options(self) -> dict:
        line = next(text for text in (BASE / "Dockerfile").read_text(encoding="utf8").splitlines() if text.startswith("CMD "))
        command = json.loads(line[4:])
        self.assertEqual(command[:2], ["gunicorn", "parliamentgit.wsgi:application"])
        return dict(zip(command[2::2], command[3::2]))

    def test_a_reader_on_a_slow_line_is_not_cut_off_by_the_worker_limit(self):
        # gunicorn's "sync" worker reports to the arbiter only between requests (gunicorn/workers/sync.py), so the
        # arbiter kills it when one answer takes longer than --timeout to send. Its threaded worker reports from its
        # main loop while threads answer (gunicorn/workers/gthread.py).
        options = self.options()
        self.assertEqual(options.get("--worker-class"), "gthread")
        self.assertGreaterEqual(int(options.get("--threads", "1")), 2)
        self.assertEqual(options["--workers"], "2")
