"""The deployment kit: the files a server is set up from (docs/DEPLOYMENT.md, "First deployment").

No server and no Docker exist where these tests run, so they read the files and run the scripts' own logic: the
stack definition is read as text (CI validates it with `docker compose config` and starts it), the scripts are run
with `sh` where one exists, with stand-ins for the programs a server has.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import skipUnless

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import SimpleTestCase

from parliamentgit import healthcheck

from . import search_builder as make

BASE = Path(__file__).resolve().parent.parent
DEPLOY = BASE / "docs" / "deploy"
SH = shutil.which("sh")
needs_sh = skipUnless(SH and shutil.which("curl"), "needs sh and curl on the PATH (Git Bash on Windows, any Linux); runs in CI")


def _bash() -> str | None:
    """bash started under its own name, which is bash outside POSIX mode: it does not carry `set -e` into a command
    substitution, the difference that let a path past the guard of restore.sh. On Windows the one beside Git's sh
    (the PATH may also hold the launcher of another system under that name)."""
    if os.name != "nt":
        return shutil.which("bash")
    beside = Path(SH).with_name("bash.exe") if SH else None
    return str(beside) if beside and beside.exists() else None


BASH = _bash()


def read(path: Path) -> str:
    return path.read_text(encoding="utf8")


def services(text: str) -> dict[str, str]:
    """The text of each service of a compose file, by name (the file is written with two spaces per level)."""
    body = text.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    found, name = {}, None
    for line in body.splitlines():
        start = re.match(r"^  ([a-z][a-z0-9_-]*):\s*$", line)
        if start:
            name = start.group(1)
            found[name] = ""
        elif name:
            found[name] += line + "\n"
    return found


def sh_path(path: Path) -> str:
    """The path as the shell that runs the scripts names it: on Windows, Git Bash's /c/... form (the scripts ask for
    absolute paths, which start with a slash)."""
    if os.name != "nt":
        return str(path)
    return subprocess.run(["cygpath", "-u", str(path)], capture_output=True, text=True, check=True).stdout.strip()


def run_sh(script: Path, *args: str, env: dict | None = None, path_first: Path | None = None, shell: str | None = None) -> subprocess.CompletedProcess:
    """Run a deployment script with sh (or with `shell`). `env` is added to a small clean environment; `path_first`
    is a folder of stand-in programs put before the real PATH."""
    environ = {"PATH": os.environ["PATH"], "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "LC_ALL": "C"}
    if path_first is not None:
        environ["PATH"] = str(path_first) + os.pathsep + environ["PATH"]
    environ.update(env or {})
    return subprocess.run([shell or SH, str(script), *args], env=environ, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=120)


class ImageTests(SimpleTestCase):
    def test_static_files_are_collected_in_public_mode(self):
        # Public mode looks every static file up in a manifest of hashed names; collected with public mode off there
        # is none and every page answers 500 (reproduced on 2026-12-25, see README "Verified").
        line = next(text for text in read(BASE / "Dockerfile").splitlines() if "collectstatic" in text)
        self.assertIn("DJANGO_HTTPS=1", line)
        self.assertIn("SITE_URL=https://", line)
        secret = re.search(r"DJANGO_SECRET_KEY=(\S+)", line).group(1)
        self.assertGreaterEqual(len(secret), 50, "public mode refuses a short secret, also at build time")

    def test_the_health_check_asks_as_a_reader_would(self):
        line = next(text for text in read(BASE / "Dockerfile").splitlines() if text.startswith("HEALTHCHECK "))
        self.assertIn('"python", "-m", "parliamentgit.healthcheck"', line)


class HealthCheckTests(StaticLiveServerTestCase):
    """The container's health check must be answered when the host list holds the site's name only."""

    def test_it_asks_under_the_name_of_the_site(self):
        self.assertEqual(healthcheck.host_header("https://wetten.example"), "wetten.example")
        self.assertEqual(healthcheck.host_header("https://wetten.example:8443"), "wetten.example:8443")
        self.assertEqual(healthcheck.host_header(""), "127.0.0.1")

    def test_healthy_when_the_site_name_is_the_only_allowed_host(self):
        with self.settings(ALLOWED_HOSTS=["wetten.example"]):
            self.assertTrue(healthcheck.healthy(self.live_server_url, "https://wetten.example"))
            self.assertFalse(healthcheck.healthy(self.live_server_url, ""), "asked as 127.0.0.1 the application refuses the host")

    def test_not_healthy_when_nothing_answers(self):
        self.assertFalse(healthcheck.healthy("http://127.0.0.1:9", ""))


class ProductionStackTests(SimpleTestCase):
    def setUp(self):
        self.text = read(BASE / "docker-compose.prod.yml")
        self.services = services(self.text)

    def test_the_services(self):
        self.assertEqual(sorted(self.services), ["db", "import", "migrate", "proxy", "web"])
        self.assertIn("image: postgres:16\n", self.services["db"])
        self.assertIn("image: caddy:2", self.services["proxy"])

    def test_only_the_proxy_publishes_ports(self):
        for name, body in self.services.items():
            with self.subTest(service=name):
                self.assertEqual("ports:" in body, name == "proxy")
        ports = self.services["proxy"]
        for wanted in (":80\"", ":443\"", ":443/udp\""):
            self.assertIn(wanted, ports)

    def test_long_running_services_restart_are_checked_and_log_to_the_journal(self):
        self.assertRegex(self.text, r"(?m)^x-logging: &logging\n  driver: \$\{LOG_DRIVER:-journald\}$")
        for name in ("db", "web", "proxy"):
            with self.subTest(service=name):
                body = self.services[name]
                self.assertIn("restart: unless-stopped\n", body)
                self.assertIn("logging: *logging\n", body)
        self.assertIn("healthcheck:", self.services["db"])
        self.assertIn("healthcheck:", self.services["proxy"])
        self.assertIn("HEALTHCHECK ", read(BASE / "Dockerfile"), "the web service takes its health check from the image")
        for name in ("migrate", "import"):
            self.assertIn("logging: *logging\n", self.services[name])

    def test_secrets_come_from_the_environment_file_and_empty_ones_are_refused(self):
        self.assertNotIn("parliament:parliament@", self.text)
        self.assertNotRegex(self.text, r"POSTGRES_PASSWORD:\s*parliament\b")
        self.assertIn("POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?", self.services["db"])
        self.assertIn("@db:5432/parliament", self.text)
        self.assertRegex(self.text, r"DATABASE_URL: postgres://parliament:\$\{POSTGRES_PASSWORD:\?[^}]+\}@db:5432/parliament")
        self.assertIn("SITE_URL: ${SITE_URL:?", self.services["proxy"])
        for name in ("web", "migrate", "import"):
            self.assertIn("<<: *app", self.services[name])

    def test_data_is_on_named_volumes_and_the_web_process_cannot_write_the_archive(self):
        volumes = self.text.split("\nvolumes:\n", 1)[1]
        for name in ("pgdata", "archive", "bulk", "caddy_data", "caddy_config"):
            self.assertRegex(volumes, rf"(?m)^  {name}:")
        self.assertRegex(self.text, r"(?m)^name: parliamentgit$", "a fixed project name keeps the volume names the backup script asks for")
        self.assertIn("pgdata:/var/lib/postgresql/data", self.services["db"])
        self.assertIn("archive:/app/var/archive:ro", self.services["web"])
        self.assertIn("archive:/app/var/archive\n", self.services["import"])
        self.assertIn("caddy_data:/data", self.services["proxy"])

    def test_the_journal_keeps_14_days(self):
        conf = read(DEPLOY / "journald-parliamentgit.conf")
        self.assertRegex(conf, r"(?m)^MaxRetentionSec=14day$")
        self.assertRegex(conf, r"(?m)^MaxFileSec=1day$", "retention removes whole journal files, so a file must not span a month")

    def test_the_local_stack_has_no_proxy_of_its_own(self):
        local = read(BASE / "docker-compose.yml")
        self.assertNotIn("caddy", local)
        self.assertEqual(sorted(services(local)), ["db", "import", "migrate", "web"])


class OneImageTests(SimpleTestCase):
    """The three services that run the application use one image, built by a service that `up` always starts. With
    an image per service, `docker compose up --build` rebuilt web and migrate only (it builds what it starts, and
    the tool container is in a profile) and `docker compose run import` went on with the image of an earlier version:
    the nightly refresh and `deploy_check` ran old code on a migrated database (found in review, 2026-12-26)."""

    def test_one_image_built_by_the_migration_step_and_asked_of_no_registry(self):
        for name in ("docker-compose.yml", "docker-compose.prod.yml"):
            with self.subTest(file=name):
                text = read(BASE / name)
                found = services(text)
                shared = text.split("\nx-app: &app\n", 1)[1].split("\n\n", 1)[0]
                self.assertRegex(shared, r"(?m)^  image: parliamentgit-app$")
                self.assertRegex(shared, r"(?m)^  pull_policy: never$", "the name must not be asked of a registry")
                self.assertNotRegex(shared, r"(?m)^  build:", "a build in the shared part is an image per service again")
                self.assertEqual([service for service, body in found.items() if re.search(r"(?m)^    build:", body)], ["migrate"])
                self.assertRegex(found["migrate"], r"(?m)^    build: \.$")
                self.assertNotIn("profiles:", found["migrate"], "`up --build` must always rebuild the image")
                for service in ("web", "migrate", "import"):
                    self.assertIn("<<: *app", found[service])
                    self.assertNotRegex(found[service], r"(?m)^    (image|pull_policy):", "no service names an image of its own")
                self.assertRegex(found["web"], r"(?s)depends_on:\n      migrate:")
                self.assertRegex(found["import"], r"(?s)depends_on:\n      migrate:")

    def test_the_update_steps_rebuild_with_up(self):
        update = read(BASE / "docs" / "OPERATIONS.md").split("## Updating the site, and going back", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(update.count("docker compose up -d --build --wait"), 2, "once to update, once to go back")
        self.assertIn("parliamentgit-app", update)


class ProxyTests(SimpleTestCase):
    def setUp(self):
        self.text = "\n".join(line for line in read(DEPLOY / "caddy" / "Caddyfile").splitlines() if not line.lstrip().startswith("#"))

    def test_the_site_address_is_the_one_the_application_uses(self):
        self.assertRegex(self.text, r"(?m)^\{\$SITE_URL\} \{$")
        self.assertIn("reverse_proxy web:8000", self.text)

    def test_a_slow_or_large_upload_does_not_reach_the_application(self):
        self.assertRegex(self.text, r"(?m)^\t\trequest_buffers 1MB$")
        self.assertRegex(self.text, r"request_body \{\s+max_size 1MB\s+\}")
        self.assertNotIn("timeouts", self.text, "a time limit would cut a large file on a slow line")

    def test_no_access_log_and_no_client_address_in_the_error_log(self):
        logs = re.findall(r"(?m)^\s*log\b.*$", self.text)
        self.assertEqual([line.strip() for line in logs], ["log default {"], "an access log would store readers' addresses; the report form says none is stored")
        for field in ("request>remote_ip delete", "request>client_ip delete", "request>headers delete", "\tremote_ip delete"):
            self.assertIn(field, self.text)
        self.assertNotRegex(self.text, r"(?m)^\s*debug\b", "debug lines carry addresses where the filter does not reach")

    def test_the_application_stays_the_one_place_that_sets_security_headers(self):
        self.assertNotIn("Strict-Transport-Security", self.text)
        self.assertNotIn("Content-Security-Policy", self.text)
        proxied, own_errors = self.text.split("handle_errors", 1)
        self.assertNotRegex(proxied, r"X-[A-Za-z-]+ |Referrer-Policy", "a header set here would replace or double the application's")
        self.assertIn("X-Content-Type-Options nosniff", own_errors, "the proxy's own error answer is the one place it sets one")

    def test_the_health_check_asks_a_listener_that_writes_no_log_line(self):
        self.assertRegex(self.text, r'(?m)^http://:2020 \{\n\trespond "ok"\n\}$')
        self.assertIn('"http://127.0.0.1:2020/"', services(read(BASE / "docker-compose.prod.yml"))["proxy"])


class EnvironmentFileTests(SimpleTestCase):
    def test_every_variable_the_application_and_the_stack_read_is_explained(self):
        example = read(BASE / ".env.example")
        read_by_settings = set(re.findall(r"""(?:environ\.get|_required|_flag|_whole_number)\(\s*"([A-Z_]+)\"""", read(BASE / "parliamentgit" / "settings.py")))
        read_by_settings |= {"DATA_LICENCE_NAME", "DATA_LICENCE_URL"}  # read through a function that takes the environment
        read_by_stack = set(re.findall(r"\$\{([A-Z_]+)[:}]", read(BASE / "docker-compose.prod.yml")))
        self.assertGreaterEqual(len(read_by_settings), 15)
        self.assertEqual(read_by_stack, {"POSTGRES_PASSWORD", "SITE_URL", "LOG_DRIVER", "HTTP_PORT", "HTTPS_PORT"})
        for name in sorted(read_by_settings | read_by_stack | {"COMPOSE_FILE"}):
            with self.subTest(variable=name):
                self.assertRegex(example, rf"(?m)^#? ?{name}=")

    def test_the_contact_address_is_a_marked_open_choice(self):
        example = read(BASE / ".env.example")
        self.assertRegex(example, r"(?s)OWNER'S CHOICE, NOT MADE YET.{0,400}\nSOURCE_CONTACT=\n")


class DocumentTests(SimpleTestCase):
    """Statements of the documents that a command or a message of the kit depends on."""

    def setUp(self):
        self.runbook = read(BASE / "docs" / "DEPLOYMENT.md")

    def step(self, number: int) -> str:
        return self.runbook.split(f"\n### {number}. ", 1)[1].split("\n### ", 1)[0]

    def test_the_programs_the_steps_use_are_installed_before_they_are_used(self):
        # A new Debian server has no git; step 3 starts with "git clone" (found in review, 2026-12-26).
        self.assertRegex(self.step(1), r"(?m)^sudo apt install git curl\b")
        self.assertIn("git clone", self.step(3))

    def test_the_check_of_the_journal_rule_prints_the_two_lines_in_force_only(self):
        # Without the "^" the commented defaults of the main file are printed too.
        wanted = "grep -E '^Max(RetentionSec|FileSec)'"
        self.assertIn(wanted, read(DEPLOY / "journald-parliamentgit.conf"))
        self.assertIn(wanted.replace("|", "\\|"), self.step(2))

    def test_nothing_opens_the_site_before_the_step_that_waits_for_the_owner(self):
        # "docker compose up" without the name of a service starts the proxy: the site would be public, and empty.
        for number in range(1, 10):
            with self.subTest(step=number):
                blocks = re.findall(r"(?ms)^```\n(.*?)^```", self.step(number))
                started = [line.split("#")[0].strip() for block in blocks for line in block.splitlines() if re.search(r"compose (up|start|restart)\b", line)]
                self.assertEqual(started, ["docker compose up -d --wait db"] if number == 4 else [])
                self.assertNotIn("parliamentgit-purge-reports.timer\n", "".join(line + "\n" for block in blocks for line in block.splitlines() if "enable" in line),
                                 "its job needs the running application")
        opening = self.step(10)
        self.assertLess(opening.index("the owner says yes"), opening.index("\ndocker compose up -d --wait"))
        self.assertLess(opening.index("import deploy_check"), opening.index("\ndocker compose up -d --wait"))
        self.assertIn("docker compose stop proxy", opening)

    def test_a_restore_on_a_new_server_opens_the_site_after_the_data_is_back(self):
        section = self.runbook.split("### Restoring for real", 1)[1].split("\n### ", 1)[0]
        order = [section.index(words) for words in ("docker compose up -d --wait db", "--replace-live-database\n", "import deploy_check", "docker compose up -d --wait  ")]
        self.assertEqual(order, sorted(order))

    def test_the_cross_check_is_a_step_after_the_data_and_is_called_optional(self):
        # The command came with work item 29 on the main line; a first deployment runs it after the data is there.
        moved = self.step(5)
        self.assertIn("docker compose run --rm import cross_check 56", moved)
        self.assertLess(moved.index("import loaddata"), moved.index("import cross_check 56"))
        about = moved.split("import cross_check 56", 1)[1]
        self.assertIn("optional", about.lower())
        self.assertIn("no request", about)
        self.assertIn("cross_check", self.step(6))
        from django.core.management import get_commands
        self.assertIn("cross_check", get_commands(), "the runbook names a command that does not exist")

    def test_the_person_lookup_is_an_optional_step_with_its_requests_and_its_order(self):
        # Work item 26.
        section = self.runbook.split("### The person lookup", 1)[1].split("\n### ", 1)[0]
        order = [section.index(f"docker compose run --rm import {c}") for c in ("read_register 56", "match_names 56", "cross_check 56 --check sheet-signatories")]
        self.assertEqual(order, sorted(order))
        for wanted in ("data.dekamer.be", "one request per 5 seconds", "18 requests", "test data", "makes no request", "run it again after"):
            self.assertIn(wanted, section)
        from django.core.management import get_commands
        for command in ("read_register", "match_names"):
            self.assertIn(command, get_commands(), "the runbook names a command that does not exist")

    def test_the_votes_are_a_bulk_step_with_its_pace_its_dry_run_and_its_time(self):
        # Work item 25, added when the deployment kit and the votes met on one branch.
        section = self.runbook.split("### Reading the votes of the plenary", 1)[1].split("\n### ", 1)[0]
        for wanted in ("docker compose run --rm import import_votes 56 --dry-run", "docker compose run --rm import import_votes 56\n",
                       "one request per 5 seconds", "143 report(s), about 16 min 46 s", "about 17 minutes", "has not been made",
                       "ends with an error", "does not read votes"):
            self.assertIn(wanted, section)
        moved = self.step(5)
        self.assertIn("docker compose run --rm import import_votes 56 --dry-run", moved)
        self.assertNotIn("import import_votes 56\n", moved, "step 5 only prints the plan; the run that asks the site is its own section")
        self.assertIn("import_votes", self.step(6))
        self.assertIn("import_votes 56", read(BASE / "docs" / "OPERATIONS.md"))

    def test_every_section_of_the_runbook_that_is_named_somewhere_exists(self):
        headings = [re.sub(r"^#+ (\d+\. )?", "", line).strip() for line in self.runbook.splitlines() if line.startswith("#")]
        places = [BASE / "reader" / "readiness.py", BASE / ".env.example", BASE / "README.md", BASE / "docker-compose.yml", BASE / "docker-compose.prod.yml",
                  BASE / "docs" / "OPERATIONS.md", BASE / "docs" / "DEVELOPMENT-PLAN.md", *sorted(path for path in DEPLOY.iterdir() if path.is_file())]
        found = 0
        for path in places:
            text = re.sub(r'"\n\s*f?"', "", read(path))  # a Python text written over two lines is one text
            for name in re.findall(r'docs/DEPLOYMENT\.md`?, \\?"([^"\\]+)', text):
                found += 1
                with self.subTest(file=path.name, section=name):
                    self.assertTrue([heading for heading in headings if heading.startswith(name)], f"no heading starts with {name!r}")
        self.assertGreaterEqual(found, 12)
        for name in re.findall(r'\(\\"([^"\\]+)\\"\)', read(BASE / "reader" / "readiness.py")):  # a second section named in the same hint
            self.assertIn(name, headings)


class UnitFileTests(SimpleTestCase):
    def test_each_timer_starts_a_service_of_its_name_and_catches_up_after_downtime(self):
        for name in ("parliamentgit-backup", "parliamentgit-purge-reports", "parliamentgit-refresh"):
            with self.subTest(unit=name):
                timer, service = read(DEPLOY / f"{name}.timer"), read(DEPLOY / f"{name}.service")
                self.assertRegex(timer, r"(?m)^OnCalendar=")
                self.assertRegex(timer, r"(?m)^Persistent=true$")
                self.assertRegex(timer, r"(?m)^WantedBy=timers\.target$")
                self.assertRegex(service, r"(?m)^Type=oneshot$")
                self.assertRegex(service, r"(?m)^ExecStart=/")

    def test_the_backup_starts_after_the_refresh_window(self):
        def hour(name):
            return int(re.search(r"(?m)^OnCalendar=\*-\*-\* (\d\d):", read(DEPLOY / f"{name}.timer")).group(1))

        self.assertGreaterEqual(hour("parliamentgit-backup"), hour("parliamentgit-refresh") + 2)


class ScriptFileTests(SimpleTestCase):
    SCRIPTS = ("backup.sh", "restore.sh", "smoke-test.sh")

    def test_scripts_stop_at_the_first_failure_and_at_an_unset_variable(self):
        for name in self.SCRIPTS:
            with self.subTest(script=name):
                text = (DEPLOY / name).read_bytes().decode("utf8")
                self.assertTrue(text.startswith("#!/bin/sh\n"))
                self.assertRegex(text, r"(?m)^set -eu$")
                self.assertNotIn("\r", text, "a script with Windows line ends does not start on a server")

    def test_no_script_deletes_a_folder_it_did_not_check(self):
        # Every "rm -rf" is on a folder the script made with mktemp, or on the path set_below_root accepted.
        allowed = {"smoke-test.sh": ['rm -rf "$work"'], "restore.sh": ['rm -rf -- "$checked_path"'] * 2, "backup.sh": []}
        for name in self.SCRIPTS:
            with self.subTest(script=name):
                found = [line.strip().strip("'").removeprefix("trap '").removesuffix("' EXIT") for line in read(DEPLOY / name).splitlines()
                         if "rm -r" in line and not line.lstrip().startswith("#")]
                self.assertEqual(found, allowed[name])
        restore = read(DEPLOY / "restore.sh")
        self.assertIn('set_below_root "$dest"\n    rm -rf -- "$checked_path"', restore)
        self.assertIn('set_below_root "$1"\n        [ -d "$checked_path" ] || die "$checked_path is not a folder"\n        rm -rf -- "$checked_path"', restore)

    def test_no_refusal_passes_through_a_command_substitution(self):
        # Inside $( ... ) a refusal ends the substitution only, and bash under its own name goes on after it even
        # with set -e: that is how a path once got past the guard. So no function of the scripts is called there.
        texts = {name: read(DEPLOY / name) for name in ("backup.sh", "restore.sh", "backup-settings.sh")}
        functions = {match for text in texts.values() for match in re.findall(r"(?m)^([a-z_]+)\(\) \{$", text)}
        self.assertTrue({"die", "set_below_root", "set_allowed_root", "load_backup_settings", "read_backup_settings"} <= functions)
        for name, text in texts.items():
            code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
            for function in sorted(functions):
                with self.subTest(script=name, function=function):
                    self.assertNotRegex(code, rf"\$\(\s*{function}\b")
        # ... and where the guard itself asks a program for an answer, a failure is handled on the spot.
        guard = texts["restore.sh"].split("set_allowed_root() {", 1)[1].split("# set_live_archive", 1)[0]
        for line in guard.splitlines():
            if "=$(" in line:
                self.assertIn(") || die ", line)

    def test_the_restore_root_is_not_where_the_system_clears_by_age(self):
        default = re.search(r"(?m)^DEFAULT_ROOT=(\S+)$", read(DEPLOY / "restore.sh")).group(1)
        self.assertFalse(default.startswith(("/tmp", "/var/tmp")), "Debian 13 removes what lay 30 days in /var/tmp, an empty folder included")
        for path in (BASE / "docs" / "DEPLOYMENT.md", BASE / "docs" / "OPERATIONS.md", DEPLOY / "backup.env.example", DEPLOY / "restore.sh"):
            named = re.findall(r"/[A-Za-z/]*parliamentgit-restore", read(path))
            with self.subTest(file=path.name):
                self.assertTrue(named)
                self.assertEqual(set(named), {default})

    @skipUnless(os.name == "posix", "Windows keeps no file modes; runs in CI")
    def test_the_scripts_can_be_started_as_the_documents_and_the_backup_unit_start_them(self):
        # "sudo docs/deploy/backup.sh" and ExecStart= of the unit run the file itself: without the mode they fail.
        for name in self.SCRIPTS:
            with self.subTest(script=name):
                self.assertTrue(os.access(DEPLOY / name, os.X_OK), f"{name} is not executable: git update-index --chmod=+x")
        self.assertIn("ExecStart=/opt/parliamentgit/docs/deploy/backup.sh\n", read(DEPLOY / "parliamentgit-backup.service"))

    def test_scripts_parse(self):
        if not SH:
            self.skipTest("needs sh on the PATH")
        for name in self.SCRIPTS:
            with self.subTest(script=name):
                done = subprocess.run([SH, "-n", str(DEPLOY / name)], capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stderr)


@needs_sh
class BackupGuardTests(SimpleTestCase):
    """backup.sh stops before it contacts anything when a setting is missing. The programs it would call are
    stand-ins that record that they were called."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="backupguard-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for program in ("restic", "docker", "curl"):
            stand_in = self.bin / program
            stand_in.write_text(f'#!/bin/sh\necho "{program} $*" >> "{(self.tmp / "calls").as_posix()}"\n', encoding="utf8", newline="\n")
            stand_in.chmod(0o755)
        self.settings = self.tmp / "backup.env"

    def run_backup(self, settings: str):
        self.settings.write_text(settings, encoding="utf8", newline="\n")
        return run_sh(DEPLOY / "backup.sh", env={"BACKUP_ENV_FILE": self.settings.as_posix()}, path_first=self.bin)

    def calls(self) -> str:
        return (self.tmp / "calls").read_text(encoding="utf8") if (self.tmp / "calls").exists() else ""

    def test_missing_settings_file(self):
        done = run_sh(DEPLOY / "backup.sh", env={"BACKUP_ENV_FILE": (self.tmp / "nothing.env").as_posix()}, path_first=self.bin)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("nothing.env", done.stderr)
        self.assertEqual(self.calls(), "")

    def test_each_required_setting_is_named_when_empty(self):
        full = {"RESTIC_REPOSITORY": "s3:https://s3.example/bucket", "RESTIC_PASSWORD_FILE": (self.tmp / "pw").as_posix(),
                "AWS_ACCESS_KEY_ID": "key", "AWS_SECRET_ACCESS_KEY": "secret", "BACKUP_HOST": "parliamentgit",
                "COMPOSE_DIR": self.tmp.as_posix()}
        (self.tmp / "pw").write_text("x", encoding="utf8")
        for missing in full:
            for value in (None, ""):
                with self.subTest(setting=missing, value=value):
                    lines = [f"{k}={v}" for k, v in full.items() if k != missing] + ([f"{missing}="] if value == "" else [])
                    done = self.run_backup("\n".join(lines) + "\n")
                    self.assertNotEqual(done.returncode, 0)
                    self.assertIn(missing, done.stderr)
                    self.assertEqual(self.calls(), "", "nothing may be contacted before the settings are complete")

    def test_a_password_file_that_does_not_exist_is_refused(self):
        done = self.run_backup(f"RESTIC_REPOSITORY=s3:https://s3.example/b\nRESTIC_PASSWORD_FILE={(self.tmp / 'none').as_posix()}\n"
                               f"AWS_ACCESS_KEY_ID=k\nAWS_SECRET_ACCESS_KEY=s\nBACKUP_HOST=h\nCOMPOSE_DIR={self.tmp.as_posix()}\n")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("RESTIC_PASSWORD_FILE", done.stderr)
        self.assertEqual(self.calls(), "")


class RestoreGuardCases:
    """restore.sh: the guard on every folder it writes to or deletes, and the flag before the live database. The
    cases run once with sh and once with bash under its own name (the classes below)."""

    SHELL: str | None = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="restoreguard-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "restore-root"
        self.root.mkdir()
        self.outside = self.tmp / "outside"
        self.outside.mkdir()
        (self.outside / "keep.txt").write_text("keep", encoding="utf8")
        # No settings file unless a test writes one: the file of a real server must never be read by a test.
        self.settings = self.tmp / "backup.env"

    def restore(self, *args: str, root: str | None = None, env: dict | None = None, path_first: Path | None = None):
        """Run restore.sh. `root` is RESTORE_ROOT in the environment (the scratch root unless given; "unset" leaves
        the variable out)."""
        environ = {"BACKUP_ENV_FILE": sh_path(self.settings)}
        if root != "unset":
            environ["RESTORE_ROOT"] = sh_path(self.root) if root is None else root
        environ.update(env or {})
        return run_sh(DEPLOY / "restore.sh", *args, env=environ, path_first=path_first, shell=self.SHELL)

    def guard(self, candidate: str, root: str | None = None):
        return self.restore("check-path", candidate, root=root)

    def test_a_folder_below_the_root_is_accepted(self):
        done = self.guard(sh_path(self.root) + "/drill-1")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.strip().endswith("/restore-root/drill-1"), done.stdout)
        self.assertTrue(done.stdout.startswith("/"))

    def test_refusals(self):
        cases = {
            "empty": "",
            "the root itself": sh_path(self.root),
            "the root with a dot": sh_path(self.root) + "/.",
            "outside": sh_path(self.outside),
            "out through ..": sh_path(self.root) + "/../outside",
            "below and out again": sh_path(self.root) + "/a/../../outside/x",
            "a name that only starts like the root": sh_path(self.root) + "-other/x",
            "relative": "restore-root/x",
            "the file system root": "/",
        }
        for label, candidate in cases.items():
            with self.subTest(case=label):
                done = self.guard(candidate)
                self.assertNotEqual(done.returncode, 0, done.stdout)
                self.assertIn("refused", done.stderr)
                self.assertEqual(done.stdout, "")

    def unsafe_roots(self):
        return (("empty", ""), ("the file system root", "/"), ("relative", "restore-root"), ("missing", sh_path(self.tmp) + "/nope"))

    def test_an_empty_or_unsafe_root_is_refused(self):
        for label, root in self.unsafe_roots():
            with self.subTest(root=label):
                done = self.guard(sh_path(self.root) + "/x", root=root)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn("RESTORE_ROOT", done.stderr)
                self.assertEqual(done.stdout, "")

    def test_with_an_unsafe_root_nothing_is_deleted(self):
        # Started with bash under its own name, the script once went on after the refusal of the root, with an empty
        # root that every absolute path lies "below", and deleted the folder (found in review, 2026-12-26).
        for label, root in self.unsafe_roots():
            with self.subTest(root=label):
                done = self.restore("clean", sh_path(self.outside), root=root)
                self.assertNotEqual(done.returncode, 0, done.stdout)
                self.assertIn("RESTORE_ROOT", done.stderr)
                self.assertNotIn("removed", done.stdout)
                self.assertEqual((self.outside / "keep.txt").read_text(encoding="utf8"), "keep")

    def test_with_an_unsafe_root_no_step_goes_on(self):
        calls, fake = self.stand_ins()
        self.write_settings()
        (self.outside / "parliament.pgdump").write_bytes(b"PGDMP")
        steps = (("fetch", sh_path(self.outside) + "/new"), ("archive", sh_path(self.outside)),
                 ("database", sh_path(self.outside), "--replace-live-database"), ("drill",))
        for step in steps:
            with self.subTest(step=step[0]):
                done = self.restore(*step, root=sh_path(self.tmp) + "/nope", path_first=fake)
                self.assertNotEqual(done.returncode, 0, done.stdout)
                self.assertIn("RESTORE_ROOT", done.stderr)
                self.assertFalse(calls.exists(), "nothing may be asked, fetched, stopped or loaded")
                self.assertFalse((self.outside / "new").exists())

    @skipUnless(os.name == "posix", "needs symbolic links, which a Windows account may not create; runs in CI")
    def test_a_link_that_leads_out_of_the_root_is_refused(self):
        (self.root / "link").symlink_to(self.outside, target_is_directory=True)
        done = self.guard(sh_path(self.root) + "/link/x")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("refused", done.stderr)

    def test_cleaning_removes_a_scratch_folder_and_nothing_outside(self):
        scratch = self.root / "drill-1"
        scratch.mkdir()
        (scratch / "file").write_text("x", encoding="utf8")
        done = self.restore("clean", sh_path(scratch))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(scratch.exists())
        self.assertTrue(self.root.exists())
        done = self.restore("clean", sh_path(self.root) + "/../outside")
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual((self.outside / "keep.txt").read_text(encoding="utf8"), "keep")

    # The root named in the settings file, where docs/deploy/backup.env.example offers the line.

    def test_the_root_named_in_the_settings_file_is_the_one_every_step_uses(self):
        custom = self.tmp / "custom-root"
        (custom / "drill-1").mkdir(parents=True)
        self.settings.write_text(f"RESTORE_ROOT={sh_path(custom)}\n", encoding="utf8", newline="\n")
        done = self.restore("check-path", sh_path(custom) + "/x", root="unset")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.strip().endswith("/custom-root/x"), done.stdout)
        done = self.restore("clean", sh_path(custom) + "/drill-1", root="unset")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((custom / "drill-1").exists())
        done = self.restore("archive", sh_path(custom) + "/now", root="unset")
        self.assertIn("/custom-root/now/archive is not a folder", done.stderr, "the path was accepted; the step stops at the missing copy")

    def test_the_settings_file_wins_over_the_environment(self):
        # As for every other setting of that file; `sudo` passes no such variable on anyway.
        custom = self.tmp / "custom-root"
        custom.mkdir()
        self.settings.write_text(f"RESTORE_ROOT={sh_path(custom)}\n", encoding="utf8", newline="\n")
        done = self.guard(sh_path(self.root) + "/x")  # below the root of the environment
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("/custom-root", done.stderr)
        self.assertEqual(self.guard(sh_path(custom) + "/x").returncode, 0)

    def test_an_empty_root_in_the_settings_file_is_refused(self):
        self.settings.write_text("RESTORE_ROOT=\n", encoding="utf8", newline="\n")
        done = self.guard(sh_path(self.root) + "/x")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("RESTORE_ROOT is empty", done.stderr)

    def test_fetch_and_database_use_the_root_of_the_settings_file(self):
        calls, fake = self.stand_ins()
        custom = self.tmp / "custom-root"
        (custom / "now").mkdir(parents=True)
        (custom / "now" / "parliament.pgdump").write_bytes(b"PGDMP")
        self.write_settings(RESTORE_ROOT=sh_path(custom))
        done = self.restore("database", sh_path(custom) + "/now", "--replace-live-database", root="unset", path_first=fake)
        self.assertEqual(done.returncode, 0, done.stderr)
        done = self.restore("fetch", sh_path(custom) + "/new", root="unset", path_first=fake)
        self.assertNotIn("RESTORE_ROOT", done.stderr)
        self.assertNotIn("refused", done.stderr)
        self.assertIn("restic dump", calls.read_text(encoding="utf8"))

    # The step that replaces the live database.

    def stand_ins(self) -> tuple[Path, Path]:
        """Stand-ins for restic and docker that record each call; one whose arguments hold $STANDIN_FAIL fails."""
        calls = self.tmp / "calls"
        fake = self.tmp / "bin"
        fake.mkdir(exist_ok=True)
        for program in ("restic", "docker"):
            stand_in = fake / program
            stand_in.write_text(
                "#!/bin/sh\n"
                f'echo "{program} $*" >> "{calls.as_posix()}"\n'
                '[ "$1" != version ] || { echo "restic 0.18.0 stand-in"; exit 0; }\n'
                'if [ -n "${STANDIN_FAIL-}" ]; then\n'
                '    case "$*" in *"$STANDIN_FAIL"*) echo "stand-in: No space left on device" >&2; exit 1 ;; esac\n'
                "fi\n", encoding="utf8", newline="\n")
            stand_in.chmod(0o755)
        return calls, fake

    def write_settings(self, **more: str) -> None:
        (self.tmp / "pw").write_text("x", encoding="utf8")
        lines = {"RESTIC_REPOSITORY": sh_path(self.tmp) + "/repo", "RESTIC_PASSWORD_FILE": sh_path(self.tmp) + "/pw", "AWS_ACCESS_KEY_ID": "key",
                 "AWS_SECRET_ACCESS_KEY": "secret", "BACKUP_HOST": "parliamentgit", "COMPOSE_DIR": sh_path(self.tmp), **more}
        self.settings.write_text("".join(f"{name}={value}\n" for name, value in lines.items()), encoding="utf8", newline="\n")

    def replace_database(self, fail: str = ""):
        calls, fake = self.stand_ins()
        dump = self.root / "now" / "parliament.pgdump"
        dump.parent.mkdir()
        dump.write_bytes(b"PGDMP")
        self.write_settings()
        done = self.restore("database", sh_path(dump.parent), "--replace-live-database", env={"STANDIN_FAIL": fail}, path_first=fake)
        return done, calls.read_text(encoding="utf8").splitlines()

    def test_the_live_database_needs_the_flag(self):
        calls, fake = self.stand_ins()
        dump = self.root / "drill-1" / "parliament.pgdump"
        dump.parent.mkdir()
        dump.write_bytes(b"PGDMP")
        self.write_settings()
        done = self.restore("database", sh_path(dump.parent), path_first=fake)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("--replace-live-database", done.stderr)
        self.assertFalse(calls.exists(), "nothing may be stopped, dropped or loaded without the flag")

    def test_the_dump_is_loaded_beside_the_live_database_before_anything_live_is_touched(self):
        done, calls = self.replace_database()
        self.assertEqual(done.returncode, 0, done.stderr)
        wanted = ["pg_restore --list", "CREATE DATABASE parliament_incoming_", "--dbname parliament_incoming_", "compose stop web", "RENAME TO"]
        at = [next((n for n, call in enumerate(calls) if text in call), None) for text in wanted]
        self.assertNotIn(None, at, calls)
        self.assertEqual(at, sorted(at), calls)
        swap = [call for call in calls if "RENAME TO" in call]
        self.assertEqual(len(swap), 1, "both names change in one call, in one transaction")
        self.assertIn("--single-transaction", swap[0])
        self.assertRegex(swap[0], r"ALTER DATABASE parliament RENAME TO parliament_before_restore_\d{14}")
        self.assertRegex(swap[0], r"ALTER DATABASE parliament_incoming_\d{14} RENAME TO parliament\b")
        self.assertFalse([call for call in calls if "DROP DATABASE" in call], "nothing is dropped when the step succeeds")
        self.assertRegex(done.stdout, r"kept as parliament_before_restore_\d{14}")

    def test_a_load_that_fails_leaves_the_live_database_and_the_running_site_alone(self):
        done, calls = self.replace_database(fail="--exit-on-error")  # the load itself: a full disk, a damaged dump
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertFalse([call for call in calls if "stop web" in call or "RENAME" in call or "pg_terminate_backend" in call], calls)
        self.assertRegex(calls[-1], r"DROP DATABASE IF EXISTS parliament_incoming_\d{14} WITH \(FORCE\)$")
        self.assertIn("The live database parliament was not changed", done.stderr)
        self.assertIn("the site kept running", done.stderr)
        self.assertNotIn("loaded. Next", done.stdout)

    def test_an_exchange_that_fails_starts_the_site_again_on_the_unchanged_database(self):
        done, calls = self.replace_database(fail="RENAME TO")
        self.assertEqual(done.returncode, 1, done.stdout)
        stop = next(n for n, call in enumerate(calls) if "compose stop web" in call)
        start = next(n for n, call in enumerate(calls) if "compose start web" in call)
        self.assertLess(stop, start)
        self.assertTrue([call for call in calls if "DROP DATABASE IF EXISTS parliament_incoming_" in call])
        self.assertIn("The live database parliament was not changed", done.stderr)
        self.assertIn("started again", done.stderr)

    def test_a_site_that_cannot_be_started_again_is_said_with_the_command(self):
        done, calls = self.replace_database(fail="web")  # stopping fails, and so does starting
        self.assertEqual(done.returncode, 1)
        self.assertFalse([call for call in calls if "RENAME" in call])
        self.assertIn("docker compose up -d --wait", done.stderr)

    def test_an_unknown_step_prints_the_usage(self):
        done = self.restore("everything")
        self.assertEqual(done.returncode, 2)
        self.assertIn("drill", done.stderr)


@needs_sh
class RestoreGuardTests(RestoreGuardCases, SimpleTestCase):
    SHELL = SH


@skipUnless(SH and BASH, "needs bash; runs in CI")
class RestoreGuardWithBashTests(RestoreGuardCases, SimpleTestCase):
    """The same cases with bash started as bash: outside POSIX mode a failure inside $( ... ) does not end the
    script, so every refusal must end it by itself."""

    SHELL = BASH


@needs_sh
class ArchiveVerificationTests(SimpleTestCase):
    """restore.sh verify-archive: every file must have the SHA-256 digest it is named after."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="verifyarchive-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        import hashlib

        self.digests = []
        for n in range(3):
            raw = f"stored copy {n}".encode()
            digest = hashlib.sha256(raw).hexdigest()
            (self.tmp / digest[:2]).mkdir(exist_ok=True)
            (self.tmp / digest[:2] / digest).write_bytes(raw)
            self.digests.append(digest)

    def verify(self):
        return run_sh(DEPLOY / "restore.sh", "verify-archive", sh_path(self.tmp))

    def test_an_intact_archive(self):
        done = self.verify()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("3 files", done.stdout)

    def test_an_altered_file_is_named(self):
        victim = self.tmp / self.digests[1][:2] / self.digests[1]
        victim.write_bytes(b"altered")
        done = self.verify()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn(self.digests[1], done.stderr)
        self.assertNotIn(self.digests[0], done.stderr)

    def test_a_write_that_was_cut_off_is_named_and_is_not_an_error(self):
        (self.tmp / self.digests[0][:2] / "tmpab12cd").write_bytes(b"half a file")
        done = self.verify()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("3 files", done.stdout)
        self.assertIn("tmpab12cd", done.stderr)
        self.assertIn("--exclude 'tmp*'", read(DEPLOY / "backup.sh"), "the backup leaves the same files out")

    def test_an_empty_folder_is_not_an_archive(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        done = run_sh(DEPLOY / "restore.sh", "verify-archive", sh_path(empty))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("no files", done.stderr)


@needs_sh
class SmokeTestAgainstTheSiteTests(StaticLiveServerTestCase):
    """The smoke test of a deployment, run against Django's live test server with a few stored dossiers."""

    def test_the_site_passes(self):
        d = make.dossier(1, "Wetsvoorstel over de pensioenen", **{"Eurovoc-hoofddescriptor": "PENSIOENREGELING"})
        make.text(d, "001", [("nl", "Een paragraaf over pensioenen.")])
        done = run_sh(DEPLOY / "smoke-test.sh", self.live_server_url)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("ok   /healthz", done.stdout)
        self.assertIn("ok   /static/", done.stdout)
        self.assertRegex(done.stdout, r"(?m)^All \d+ checks passed")
        self.assertNotIn("FAIL", done.stdout)

    def test_a_site_without_data_passes(self):
        # As CI runs it, straight after the first start: the pages must answer before any dossier is stored.
        done = run_sh(DEPLOY / "smoke-test.sh", self.live_server_url)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_a_dossier_and_an_overview_can_be_asked_for_by_name(self):
        make.dossier(7, "Wetsvoorstel zeven")
        done = run_sh(DEPLOY / "smoke-test.sh", self.live_server_url, "--dossier", "56K0007", "--legislature", "56")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("ok   /d/56K0007/", done.stdout)
        self.assertIn("ok   /overview/56/", done.stdout)
        done = run_sh(DEPLOY / "smoke-test.sh", self.live_server_url, "--dossier", "56K0999")
        self.assertEqual(done.returncode, 1)
        self.assertIn("FAIL /d/56K0999/", done.stdout)

    def test_search_engines_are_kept_out_until_the_site_is_opened_to_them(self):
        make.dossier(7, "Wetsvoorstel zeven")
        script = DEPLOY / "smoke-test.sh"
        with self.settings(SEARCH_ENGINES=False):
            done = run_sh(script, self.live_server_url)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("ok   search engines /downloads/dossiers.csv", done.stdout)
            self.assertEqual(run_sh(script, self.live_server_url, "--listed").returncode, 1)
        with self.settings(SEARCH_ENGINES=True, SITE_URL=self.live_server_url):
            done = run_sh(script, self.live_server_url)
            self.assertEqual(done.returncode, 1)
            self.assertIn("FAIL search engines /  not told to stay out", done.stdout)
            self.assertIn("FAIL /robots.txt", done.stdout)
            done = run_sh(script, self.live_server_url, "--listed")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_it_asks_for_an_address(self):
        done = run_sh(DEPLOY / "smoke-test.sh")
        self.assertEqual(done.returncode, 2)
        self.assertIn("usage", done.stderr.lower())


class _Broken(BaseHTTPRequestHandler):
    """A site in which the start page fails and static files are not served; everything else answers."""

    def do_GET(self):
        if self.path == "/":
            status, body = 500, b"Server Error (500)"
        elif self.path == "/healthz":
            status, body = 200, b"ok"
        else:
            status, body = 404, b"Not Found"
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@needs_sh
class SmokeTestAgainstABrokenSiteTests(SimpleTestCase):
    def test_a_failing_page_is_named_with_its_status_and_the_script_fails(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Broken)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        done = run_sh(DEPLOY / "smoke-test.sh", f"http://127.0.0.1:{server.server_port}")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("ok   /healthz", done.stdout)
        self.assertRegex(done.stdout, r"FAIL / +status 500")
        self.assertIn("FAIL /search/", done.stdout)
        self.assertRegex(done.stdout, r"(?m)^\d+ of \d+ checks failed")

    def test_a_site_that_does_not_answer_is_said_in_the_words_the_runbook_quotes(self):
        import socket

        with socket.socket() as probe:  # a port nothing listens on: taken, then given back
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        done = run_sh(DEPLOY / "smoke-test.sh", f"http://127.0.0.1:{port}")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        lines = [line for line in done.stdout.splitlines() if line.startswith("FAIL ")]
        self.assertGreaterEqual(len(lines), 10)
        for line in lines:
            self.assertIn("no answer", line)
        self.assertEqual(done.stderr, "", "no stray message of a program the script calls")
        step = read(BASE / "docs" / "DEPLOYMENT.md").split("### 10. Opening the site", 1)[1].split("\n### ", 1)[0]
        self.assertIn("with `no answer`", step)


if __name__ == "__main__":  # pragma: no cover
    sys.exit("run with: manage.py test tests.test_deploy_kit")
