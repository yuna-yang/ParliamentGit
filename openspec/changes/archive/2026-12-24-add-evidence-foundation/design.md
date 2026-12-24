# Design

## Context

Greenfield project. Verified source facts (probed 2026-12-24, see docs/DEVELOPMENT-PLAN.md): the Chamber serves a
static dossier fiche at `https://www.dekamer.be/flwb/html/55/N/55K3719.html` (ISO-8859-1 HTML, ETag, Last-Modified),
bill documents as numbered PDFs `/FLWB/PDF/55/3719/55K3719001.pdf`, robots.txt Crawl-delay 5 s, official acts carry no
copyright. There is no XML or API. The fiche lists sub-documents with type, dates, size and authors in nested tables.
The development machine has no Docker or PostgreSQL, so container files and PostgreSQL runs cannot be exercised
locally; tests run on SQLite and the same models run on PostgreSQL in CI.

## Goals / Non-Goals

**Goals:** a small, boring, auditable import path; immutable evidence; identical behaviour offline and live.
**Non-Goals:** PDF text, XML/XSLT, comparison, votes, identity resolution of people, releases, REST API, React/HTMX,
Danish adapter. The model keeps `jurisdiction` and `chamber` columns so these can be added without migration of keys.

## Decisions

1. **One Django project, apps `sources` (models, manifest, fetch, fiche parser, commands) and `reader` (views).**
   Alternative: separate service. Rejected: solo project, one deployable.
2. **Manifest in TOML.** Parsed with stdlib `tomllib`; no new dependency. The earlier spec mentioned YAML; TOML is
   equivalent for this purpose.
3. **Parser uses `lxml.html` on bytes decoded with the declared encoding (ISO-8859-1 default for dekamer.be).**
   Parser is pure (bytes in, dataclasses out) so it is testable without Django or network.
4. **Snapshots are rows plus files under `SOURCE_ARCHIVE_DIR`** named by digest; the row is never updated after
   creation (enforced in `save()`), deletion is blocked in the model.
5. **Idempotence by digest.** Same digest for the same canonical URL returns the existing snapshot. Documents are
   upserted on (dossier, number) and point to the snapshot they came from; authors are replaced inside the same
   transaction as the documents for that dossier.
6. **Fetching with `urllib.request`**: HTTPS only, host allowlist checked before the request and on every redirect,
   timeout, byte cap, per-host 5 s spacing, identifying User-Agent. No new dependency.
7. **Settings parse `DATABASE_URL` (postgres/postgresql/sqlite)** in 20 lines instead of adding a package; missing
   value is an error.
8. **Authors are stored as printed (name string, party string, role string)**; no person identity table yet, because
   identity resolution needs the membership roster and review desk (later change).

## Risks / Trade-offs

- Fiche layout may change (site migrated in 2023) → parser fails loudly on missing required parts; snapshot kept for
  diagnosis; fixtures include a layout-drift test.
- SQLite in tests may hide PostgreSQL differences → keep models portable, CI runs the same suite on PostgreSQL.
- Container files untested locally → marked unverified in the plan and README until CI or the user runs them.
- Name format on the fiche ("Sander, Loones" = given, family) is inconsistent → stored raw, with no normalisation.
