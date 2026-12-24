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

    def test_sqlite_relative_and_memory(self):
        self.assertEqual(parse_database_url("sqlite:///x.db", BASE)["NAME"], str(BASE / "x.db"))
        self.assertEqual(parse_database_url("sqlite:///:memory:", BASE)["NAME"], ":memory:")

    def test_missing_and_unsupported(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "DATABASE_URL is not set"):
            parse_database_url(None, BASE)
        with self.assertRaisesMessage(ImproperlyConfigured, "mysql"):
            parse_database_url("mysql://u@h/db", BASE)
        with self.assertRaises(ImproperlyConfigured):
            parse_database_url("postgres://u@/", BASE)

    def test_application_refuses_to_start_without_database_url(self):
        env = {"DJANGO_SECRET_KEY": "x", "PATH": "", "SYSTEMROOT": "C:/Windows"}
        proc = subprocess.run([sys.executable, "manage.py", "check"], cwd=BASE, env=env, capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("DATABASE_URL", proc.stderr)
