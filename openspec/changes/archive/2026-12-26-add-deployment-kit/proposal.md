## Why

Work item 21 of `docs/DEVELOPMENT-PLAN.md` was "first deployment and reader test". The owner has not chosen where the site runs (the standing answer is "not now") and has decided to skip the reader test. What can be done without a server is everything that turns the first deployment into a short sequence of checked commands. Reading the existing files against a working public site showed these gaps:

- **The public profile would answer every page with an error.** The image collects its static files with throw-away settings in which public mode is off, so no manifest of hashed file names is written; in public mode the application looks every static file up in that manifest. Reproduced on the authoring machine: files collected as the `Dockerfile` does, then the home page in public mode, gives status 500 (`Missing staticfiles manifest entry for 'reader/site.css'`). CI never saw it because its container job runs with public mode off.
- The compose file has a database password written in it, publishes the web port, starts the proxy from a command line without a configuration file, and has no restart policy and no limit on logs.
- Nothing makes backups, nothing restores one, and nothing says when the site is ready: the plan's decisions of section 7.3 (nightly encrypted copies off the server, 30 daily and 12 monthly, a restore tried before the site is announced; logs kept 14 days) exist only as a table.
- `docs/DEPLOYMENT.md` describes each command but not the order from an empty server to a public site, and not how the data already fetched on the authoring machine gets there.

## What Changes

- **Image**: static files are collected in public mode, so the manifest exists; the same image still serves them with public mode off. A test pins it.
- **`docker-compose.prod.yml`**, the stack for the server: PostgreSQL 16 on a named volume with no published port, the one-shot `migrate`, the web process with no published port, the `import` tool container, and Caddy with a configuration file (`docs/deploy/caddy/Caddyfile`) that obtains and renews the certificate for the host of `SITE_URL` by itself. Health checks and restart policies on every long-running service; container logs go to the server's journal, which a small configuration file keeps for 14 days; the database password and the site address come from `.env` only, and the stack refuses to start without them. The proxy writes no access log, so no reader's network address is stored. The proxy profile of `docker-compose.yml` is removed: that file stays the local and CI stack.
- **Backups with restic** (`docs/deploy/backup.sh`, a systemd service and timer): a database dump streamed from the database container, then the snapshot archive and `.env`, encrypted on the server before upload to any S3-compatible storage; 30 daily and 12 monthly copies kept; the repository is checked after every run; an optional check-in address is told about start, success and failure. restic gives encryption, snapshots and that retention in one tool, so nothing else is added.
- **Restore** (`docs/deploy/restore.sh`): `drill` restores the newest backup into a scratch folder and a scratch database, checks that every archived file still has the digest it is named after and that every snapshot row of the restored database has its file, prints the counts and removes the scratch copies; `fetch`, `database` and `archive` are the steps of a real restore. Everything that deletes or replaces is guarded: a path is resolved and accepted only strictly below the allowed root, empty settings are refused, the live database is replaced only with an explicit flag and never by the drill.
- **`manage.py deploy_check`**: Django's own deployment checks plus checks of this site registered in the same framework, which refuse to call the site ready when public mode is off, the database is not PostgreSQL, migrations are unapplied, no dossier is stored, the archive does not hold the files the database names, stored texts are missing from the search index, comparisons wait for their count, no refresh run completed in the last days, or no check-in address is set. Open choices of the owner (the contact address sent to the source site, the contact shown on the report form) are printed as notes and do not refuse.
- **`docs/deploy/smoke-test.sh`**: requests a list of pages and endpoints with `curl` and checks the status and a text each must contain, a static file named by the home page, and the security headers. It runs in CI against the compose stack and, in the test suite, against Django's live test server.
- **CI**: `shellcheck` on the scripts, `docker compose config` on the production file, the production stack started with Caddy's own local certificate and the smoke test run through the proxy in public mode.
- **Documentation**: `docs/DEPLOYMENT.md` gets a numbered first-run runbook with the expected output of each check, every `.env` variable explained, and the two ways to bring the data in (move the local database, or move only the page records and read the texts again from the copied archive), measured on the local copy. New `docs/OPERATIONS.md` for the owner in plain language: what to look at each week, what each alarm means, how to stop the refresh, restore, update and roll back, and how much disk the site needs now and per year. A timer for the daily `purge_reports` job that the report form promises.

Not in this change: a deployment (no server exists), any request to the Chamber's site, a choice of provider, domain, storage bucket or monitoring service, rate limiting in the proxy, log shipping, and the reader test (skipped by the owner's decision).

## Capabilities

### New Capabilities

- `deployment-kit`: the production stack definition, backups and restore with their guards, the readiness check, the smoke test and the documents that carry a first deployment and the running of the site.

### Modified Capabilities

- `runtime-environment`: the image serves static files in public mode; CI checks the scripts, validates and starts the production stack and runs the smoke test.

## Impact

New: `docker-compose.prod.yml`, `docs/deploy/caddy/Caddyfile`, `docs/deploy/backup.sh`, `docs/deploy/restore.sh`, `docs/deploy/smoke-test.sh`, `docs/deploy/backup.env.example`, `docs/deploy/journald-parliamentgit.conf`, systemd units for the backup and for `purge_reports`, `reader/readiness.py`, `reader/management/commands/deploy_check.py`, `docs/OPERATIONS.md`, `tests/test_deploy_check.py`, `tests/test_deploy_kit.py`. Changed: `Dockerfile` (static files), `docker-compose.yml` (proxy profile removed), `reader/apps.py` (registers the checks), `parliamentgit/settings.py` (one setting: the days within which a refresh must have completed), `.env.example`, `.github/workflows/ci.yml`, `docs/DEPLOYMENT.md`, `README.md`, `docs/DEVELOPMENT-PLAN.md` (row 21). No new Python dependency, no migration. On the server: Docker with the compose plugin, restic 0.17 or later, systemd.
