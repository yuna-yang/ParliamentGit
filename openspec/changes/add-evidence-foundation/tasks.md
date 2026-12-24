# Tasks

## 1. Project skeleton and configuration

- [x] 1.1 Create `pyproject.toml`, Django project `parliamentgit`, apps `sources` and `reader`; settings read env, parse `DATABASE_URL` (postgres/sqlite), fail on missing or unsupported value. Verify: tests for missing and unsupported settings pass.
- [x] 1.2 Add `Dockerfile`, `docker-compose.yml` (web + PostgreSQL), `.env.example`, `.gitignore`, `.github/workflows/ci.yml` (migrate on PostgreSQL service, `makemigrations --check`, tests). Verify: files parse (YAML lint); mark as not run locally in README.

## 2. Evidence model

- [x] 2.1 Models `Dossier`, `SourceSnapshot` (immutable), `Document`, `DocumentAuthor` with migrations. Verify: tests for immutability of snapshots and uniqueness (dossier, number).

## 3. Manifest, fetching and parsing

- [x] 3.1 Manifest loader with validation and allowlist check. Verify: tests for valid, missing-field, bad host, non-HTTPS.
- [x] 3.2 Bounded fetcher (timeout, size cap, redirect host check, 5 s spacing). Verify: tests against a local test server for oversize, redirect to foreign host, success.
- [x] 3.3 Fiche parser (pure). Verify: synthetic fixture tests plus malformed-page and layout-drift tests; real-page run recorded in the plan.

## 4. Commands and reader

- [x] 4.1 `import_case` (offline and live) with snapshot and idempotence logic. Verify: running twice leaves counts unchanged; changed bytes add a snapshot.
- [x] 4.2 `check_case` comparing the manifest `[expect]` table with stored rows, non-zero exit on mismatch. Verify: pass and fail tests.
- [x] 4.3 `/d/<dossier>/` template view with escaping, 404 handling, no stance wording. Verify: view tests including hostile title and unknown dossier.

## 5. Documentation and end-to-end check

- [x] 5.1 README with commands, limits (no Docker/PostgreSQL run locally) and docs sync with `docs/DEVELOPMENT-PLAN.md`. Verify: commands in README run as written for the offline path.
- [x] 5.2 Run the full path on the real saved Chamber fiche for 55K3719 (offline file, no extra request): five documents 001 to 005, authors of 004 include Van Quickenborne and Loones. Verify: `check_case 55K3719` passes; result recorded in the README.
- [x] 5.3 `openspec validate add-evidence-foundation` passes.
