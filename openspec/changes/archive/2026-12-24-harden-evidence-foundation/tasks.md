## 1. Parser and model

- [x] 1.1 Parser 0.2 with end marker, full codes, kept rows, linked documents, calendar; verified on the real pages of 55K3719 and 55K3469
- [x] 1.2 Models: content digest, kind, origin, final URL, rights note, ImportRun, StageEvent, full document code, text fields for printed values
- [x] 1.3 Immutable queryset and PostgreSQL trigger migration (trigger not executed: no PostgreSQL here)
- [x] 1.4 Archive read-back with digest verification

## 2. Import, fetch, manifest

- [x] 2.1 Handler registry; parse all then one transaction
- [x] 2.2 Fetch: incomplete response, port, malformed URL, shared site spacing, deadline, truthful user agent
- [x] 2.3 Manifest: unknown keys refused, retrieval time for files, one dossier page; check fails when nothing checked

## 3. Runtime and reader

- [x] 3.1 Settings: public mode, CSP, WhiteNoise, admin/session/CSRF middleware; database URL options
- [x] 3.2 Python pin, Dockerfile collectstatic + healthcheck, compose migrate/import/proxy services, CI container smoke test and deploy check (none executed locally)
- [x] 3.3 Reader: index, stylesheet, calendar, provenance line, health endpoint

## 4. Verify

- [x] 4.1 Test suite (SQLite in memory), `makemigrations --check`, `check --deploy` in public mode
- [x] 4.2 Real page: import, check, re-import reuses the snapshot
