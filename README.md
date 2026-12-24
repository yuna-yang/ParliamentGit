# Parliament Git

Reconstructs how a bill changes through a parliament, with every statement tied to a source you can open.
First jurisdiction: the Belgian federal Chamber. Product design: `Who-Wrote-the-Law.md`. Plan, evidence and the
Belgium-vs-Denmark decision: `docs/DEVELOPMENT-PLAN.md`. Specs and change history: `openspec/`.

## Status

Work item 1 (`add-evidence-foundation`) is built and waiting for review. It imports a Chamber dossier page into
immutable source snapshots and records, verifies a case against expectations, and serves a plain overview page.
It does **not** yet read PDFs, votes, debates or compare texts (later items).

## Run it (Windows, uv)

```powershell
uv sync
$env:DJANGO_SECRET_KEY = "dev-only"; $env:DATABASE_URL = "sqlite:///var/dev.sqlite3"   # SQLite only for local trials
uv run python manage.py migrate
# Case A. The manifest reads var/inbox/55K3719.html (saved copy of the Chamber page; not committed).
uv run python manage.py import_case 55K3719 --offline
uv run python manage.py check_case 55K3719
uv run python manage.py runserver        # then open http://localhost:8000/d/55K3719/
uv run python manage.py test tests       # 48 tests
```

Live import (one polite request per page, 5 s spacing, allowlisted hosts only): `import_case 55K3719` without `--offline`.
Production uses PostgreSQL: `DATABASE_URL=postgres://user:pass@host:5432/name`. A missing or unsupported value stops
startup; there is no fallback database.

## Container and CI (not run on the authoring machine)

`docker compose up --build` needs a `.env` copied from `.env.example`. `.github/workflows/ci.yml` runs migrations on a
clean PostgreSQL, checks for schema drift and runs the offline tests. Neither has been executed yet.

## Layout

`sources/` importer, manifest, bounded fetcher, snapshot archive, fiche parser, commands · `reader/` pages ·
`manifests/` curated cases (TOML) · `tests/` · `docs/` · `openspec/` specs and changes.

## Verified on 2026-12-24

48 tests pass; the real 55K3719 page imports to 5 Chamber documents (+1 Senate transmission) and `check_case`
passes; re-import creates no duplicates. Details and limits: `docs/DEVELOPMENT-PLAN.md` section 5.
