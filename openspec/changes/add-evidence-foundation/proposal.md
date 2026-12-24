# Proposal

## Why

Parliament Git needs a trustworthy evidence layer before any comparison or visualisation is built. The research in
`docs/DEVELOPMENT-PLAN.md` shows the Belgian Chamber publishes only HTML and PDF, so every later feature depends on a
repeatable, auditable importer that turns a dossier page into stored records with immutable source snapshots.

## What Changes

- Add a Django project (PostgreSQL in production, SQLite allowed only when explicitly requested for local tests) with a
  repeatable container setup and CI definition.
- Add a curated case manifest format and an `import_case` command that reads a Chamber dossier fiche (offline from a
  local file, or live from an allowlisted host), stores an immutable source snapshot and upserts dossier, documents
  and listed authors.
- Add a `check_case` command that verifies a case against expectations written in the manifest.
- Add a server-rendered dossier overview page (`/d/<dossier>/`) listing documents in chronological order with source
  links and snapshot digest.
- Add tests including failure paths (malformed page, host outside allowlist, oversized response, re-import).
- Out of scope: PDF text extraction, XML, comparison, votes, plenary parsing, review desk, releases, React/HTMX
  components, any second jurisdiction. Each is a later change.

## Capabilities

### New Capabilities
- `source-ingestion`: curated manifest, allowlisted polite fetching, immutable snapshots, idempotent import of a Chamber dossier fiche.
- `dossier-reader`: public overview page of one imported dossier with chronology and source links.
- `runtime-environment`: configuration from the environment, database selection, container and CI definition.

### Modified Capabilities

## Impact

New code only (no existing code). Adds dependencies: Django, lxml, psycopg. Creates the `sources` and `reader` Django
apps, `manifests/`, `tests/fixtures/` (synthetic), `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`.
