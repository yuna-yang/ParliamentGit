## 1. Image and stacks

- [x] 1.1 Reproduce the public-mode failure of static files on the authoring machine and record it
- [x] 1.2 Tests first (`tests/test_deploy_kit.py`): the `Dockerfile` collects static files in public mode; the production stack publishes ports on the proxy only, names its volumes, has health checks, restart policies and a log driver on every long-running service, takes the password and the site address from the environment with a refusal when empty; the Caddyfile has no access log and takes its address from `SITE_URL`; watch them fail
- [x] 1.3 `Dockerfile`, `docker-compose.prod.yml`, `docs/deploy/caddy/Caddyfile`, `docs/deploy/journald-parliamentgit.conf`; remove the `public` profile from `docker-compose.yml`; `.env.example`
- [x] 1.4 Validate the Caddyfile with Caddy itself; run Caddy on a high port in front of the application on the local copy and request pages through it

## 2. Readiness check

- [x] 2.1 Tests first (`tests/test_deploy_check.py`): each refusal (public mode, database kind, migrations, no dossier, archive file missing, texts not indexed, comparisons waiting, no recent completed refresh, no check-in address), the notes that do not refuse, nothing reported without a database, the command's exit status; the PostgreSQL-only parts guarded so they run in CI
- [x] 2.2 `reader/readiness.py`, registration in `reader/apps.py`, `reader/management/commands/deploy_check.py`, setting `DEPLOY_CHECK_REFRESH_DAYS`; the tests of 2.1 pass

## 3. Smoke test

- [x] 3.1 Test first: the script against the live test server succeeds; against a server that answers an error it fails and names the page
- [x] 3.2 `docs/deploy/smoke-test.sh`; run it on the local copy through `runserver` and through Caddy

## 4. Backup and restore

- [x] 4.1 Tests first: the path guard (empty, the root itself, `..`, a link out of the root, a good path), refusal of missing settings, the live database never replaced without the flag
- [x] 4.2 `docs/deploy/backup.sh`, `docs/deploy/restore.sh`, `docs/deploy/backup.env.example`, service and timer for the backup, service and timer for `purge_reports`
- [x] 4.3 shellcheck on the three scripts; a dry run on the authoring machine with restic against a local repository, a scratch PostgreSQL and a slice of the archive: backup, retention, check, drill, a damaged file detected

## 5. Data routes, measured

- [x] 5.1 Route A on the local copy: `dumpdata` then `loaddata` into a scratch PostgreSQL, counts compared, `build_search_index`, `deploy_check`
- [x] 5.2 Route B on a slice: the text tables left out, texts read again from the archive with every outside connection blocked; time per document
- [x] 5.3 Disk: the archive, the SQLite file, the PostgreSQL database with its index, the growth a night of refresh implies

## 6. CI and documents

- [x] 6.1 `.github/workflows/ci.yml`: shellcheck, `docker compose config` on the production file, the production stack with the smoke test, the smoke test on the existing stack (written; these steps have not run: nothing was pushed)
- [x] 6.2 `docs/DEPLOYMENT.md`: status, the runbook, backup and restore, what changed in "Known gaps"; `docs/OPERATIONS.md`
- [x] 6.3 `README.md` ("Verified" entry with the numbers of the runs, status and layout), `docs/DEVELOPMENT-PLAN.md` row 21 (section 7.3 is left as it is: the row points to the documents)
- [x] 6.4 Full test suite, `openspec validate add-deployment-kit`, `makemigrations --check --dry-run`, archive the change

## 7. Found while finishing (second session, 26 December)

- [x] 7.1 The proxy's log rule tried for real with debug logging: a TLS handshake line holds the address as a field of its own; the rule removes it too, and a test refuses a `debug` line in the file
- [x] 7.2 The scripts are committed with the executable mode (the documents and the backup unit start the files themselves); a test checks it where file modes exist
- [x] 7.3 The whole test suite on the scratch PostgreSQL 16.2, so that the tests that need PostgreSQL ran before the checks on GitHub do
- [x] 7.4 A second backup and a second drill on the day's data; the open places of the documents filled from the logs of the runs
