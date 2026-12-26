## Context

The site runs on the authoring machine with SQLite and Django's development server. CI builds the image and starts `docker-compose.yml` with public mode off. No server exists; the owner has not chosen a host. Section 7.3 of the plan fixes the operating decisions: one small server in the EU with the compose stack, a systemd timer for the nightly refresh, a check-in monitor, every snapshot kept, nightly encrypted backups off the server with 30 daily and 12 monthly copies, logs for 14 days, no reader data. The authoring machine has no Docker; Caddy, restic and shellcheck were run there as stand-alone programs from their release pages, and a PostgreSQL 16.2 from the `pgserver` package was used for the database parts.

## Goals / Non-Goals

**Goals:** a first deployment that is a short list of commands with a check after each; a site that is not called ready while something required is missing; backups whose restore has been executed at least on a laptop; every claim about what was run stated with where it was run.

**Non-Goals:** deploying; choosing provider, domain, bucket or monitor; rate limiting; log shipping; a second server; zero-downtime updates; any request to the Chamber's site.

## Decisions

**A second compose file, not a profile.** `docker-compose.prod.yml` stands alone; `docker-compose.yml` stays the local and CI stack and loses its untested `public` profile. On the server `.env` holds `COMPOSE_FILE=docker-compose.prod.yml` (a variable Compose reads from `.env`), so every documented `docker compose ...` command and the existing refresh unit work unchanged. Alternative considered: one file with overrides; rejected because the two stacks differ in exactly the lines that matter (ports, password, proxy), and an override that forgets one of them fails open.

**One secret, written once.** The stack builds `DATABASE_URL` from `POSTGRES_PASSWORD`; `${VAR:?message}` makes Compose refuse an empty value. The runbook generates the password as hex so it needs no URL quoting.

**Caddy with a Caddyfile, site address from `SITE_URL`.** Caddy accepts a full `https://host` as site address, so the proxy and the application read the same variable and cannot disagree. A public host gets a certificate from Let's Encrypt; `https://localhost` gets one from Caddy's own local authority, which is how CI and a trial exercise the TLS path without a domain. `reverse_proxy` sets `X-Forwarded-Proto` itself and ignores a value sent by the client. The proxy adds no security header of its own except defaults for answers the application never produced (a 502 while the web process restarts), written with `?` so they never replace the application's. No `log` directive, so no access log; the default logger's `request>remote_ip`, `request>client_ip` and `request>headers` fields are deleted, because Caddy's own lines about a request carry it, and so is a top-level `remote_ip`, which a TLS handshake line carries at debug level (seen in a trial). Debug level stays off: one of its lines holds the address where no rule reaches, and a test refuses a `debug` line in the file. The Caddyfile is mounted as a folder, as the image's page advises.

**Logs: the journal, 14 days.** Docker's `json-file` driver rotates by size only. The stack uses the `journald` driver, and `docs/deploy/journald-parliamentgit.conf` sets `MaxRetentionSec=14day` with `MaxFileSec=1day` (retention removes whole journal files, so files must be short). The same journal holds the timers' output, so one rule covers everything. `LOG_DRIVER` overrides the driver for a machine without journald.

**Static files: collect in public mode at build time.** The storage with hashed names is used only in public mode, because tests and local runs have no manifest. Collecting with `DJANGO_HTTPS=1` writes the hashed files, the manifest and the plain files, so one image serves both modes. Alternative: collect at container start; rejected, the web container would need a writable image layer or one more volume.

**Backups with restic.** restic gives client-side encryption, deduplicated snapshots, `forget --keep-daily 30 --keep-monthly 12 --prune` and `check` in one program, and speaks S3 to any provider. The dump is streamed with `backup --stdin-from-command` (restic 0.17 or later: a failing dump cancels the snapshot, where a shell pipe would store a truncated one), so the backup writes no file on the server and has nothing to clean up. The dump is `pg_dump --format=custom --compress=0`: uncompressed so that restic's deduplication finds the unchanged tables from night to night, and restic compresses. Two snapshots a night, tagged `db` and `archive`; the archive is append-only and read after the dump, so the archive snapshot of the same or a later night always holds every file the dump names. `forget` groups by host and tags, with `--host` fixed in the settings so a rebuilt server continues the same series. The archive path is asked of Docker (`docker volume inspect`), not written down. The script reads its settings from `/etc/parliamentgit/backup.env`, which only root can read.

**Restore.** `restore.sh drill` is the routine: scratch folder under `RESTORE_ROOT`, scratch database with a fixed name that can never be the live one, digest check of every file, snapshot rows against files, counts, clean-up. `fetch`, `database --replace-live-database` and `archive` are the steps of a real restore; `archive` copies with "do not overwrite". The path guard is one function used before every write and delete: `realpath` of the candidate, `realpath` of the root, accept only `root/...`.

**Readiness as Django system checks.** The checks are registered with `deploy=True` and a tag, and return nothing unless a database is named, which is Django's own convention for checks that query. So `manage.py check --deploy` in CI is unchanged, and `manage.py deploy_check` is a thin command that runs `check --deploy` against the default database with warnings failing. Levels: Error and Warning refuse; Info is for the owner's open choices. The "waiting" figure is taken from `reader.changes.coverage`, the search figure from `legislation.searchindex.not_indexed`, so the check and the pages cannot disagree. The days allowed since the last completed refresh are a validated setting (`DEPLOY_CHECK_REFRESH_DAYS`, default 2).

**Smoke test in POSIX shell with curl.** It must run on the server and in CI without the application's environment. In the test suite it runs against Django's live test server when `sh` and `curl` exist, and says so when it is skipped.

**Bringing the data in.** The archive is addressed by digest; the address-to-digest index is the snapshot table. So a rebuild "from the archive alone" does not exist: the page records must be moved in any case. Route A moves every table with `dumpdata`/`loaddata` in the line-per-row format; route B moves everything except the text tables and reads the texts again from the copied archive with the bulk steps. Both are measured on the local copy; the runbook recommends the one that gives the same rows that were checked locally.

## Risks / Trade-offs

- [Nothing here ran on a server or under Docker on the authoring machine] → CI builds and starts the production stack and runs the smoke test; the documents say for each part where it ran; the runbook's checks are the first real run.
- [The CI additions were written without a run] → they use only commands already used in CI or documented by the tools; the report says they have not run. The tests that need PostgreSQL were run on a local PostgreSQL 16.2 instead.
- [journald driver missing on a machine] → `LOG_DRIVER` override; CI falls back to it with a visible warning.
- [restic on the server older than 0.17] → the script reads the version and refuses with the reason.
- [A root-run backup script] → it deletes nothing on the server; the only destructive commands are restic's own `forget` on the remote repository.
- [The owner loses the repository password] → the backups are unreadable by design; the runbook and the operations page say where to keep it.

## Migration Plan

No schema change. `docker-compose.yml` loses the `public` profile, which was never run anywhere. Roll back by reverting the commit.

## Open Questions

Host, domain, storage bucket, monitoring service and the contact address sent to the source site are the owner's choices; the kit marks each place.
