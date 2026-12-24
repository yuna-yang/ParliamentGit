# Parliament Git

Reconstructs how a bill changes through a parliament, with every statement tied to a source you can open.
First jurisdiction: the Belgian federal Chamber. Original product design: `Who-Wrote-the-Law.md`. Current plan, the
Belgium-or-Denmark decision and the work-item table: `docs/DEVELOPMENT-PLAN.md`. Specifications: `openspec/specs/`.

## Status

Built so far (see the table in the plan): the evidence foundation, its hardening, document text, and
amendments with an editor's review desk (`/review/`, create a login with `manage.py createsuperuser`). The
application imports a Chamber dossier page and the PDFs of its documents into immutable snapshots and records,
reads the PDF text into language columns with citable anchors, checks a case against expectations declared by
an editor, reads each amendment on an amendment sheet into its own record, and serves an overview page per
dossier, a text page per document and an amendments page.

## Run it (Windows, uv)

```powershell
uv sync
$env:DJANGO_SECRET_KEY = "dev-only"; $env:DATABASE_URL = "sqlite:///var/dev.sqlite3"   # SQLite only for local trials
uv run python manage.py migrate
# The manifests read copies of the official pages from var/inbox/ (not committed; see "Source files").
uv run python manage.py import_case 55K3719 --offline
uv run python manage.py check_case 55K3719
uv run python manage.py runserver        # then open http://localhost:8000/
uv run python manage.py test tests
```

Live import (allowlisted Chamber hosts only, one request per 5 seconds): `import_case 55K3719` without `--offline`.
Production uses PostgreSQL: `DATABASE_URL=postgres://user:pass@host:5432/name`. A missing or unsupported value stops
startup; there is no fallback database. For anything reachable from the internet set `DJANGO_HTTPS=1` and a long
random `DJANGO_SECRET_KEY` (see `.env.example`).

## Source files

Official acts carry no copyright in Belgium, but the web pages are not redistributed here. `var/` is ignored by git.
Each manifest in `manifests/` names the official URL of every source and the local copy under `var/inbox/` with the
time it was taken. To rebuild `var/inbox/`, download each URL named in the manifest once, by hand or with a live import.

## Container and CI (never run on the authoring machine)

`docker compose up --build` needs a `.env` copied from `.env.example`. `docker compose run --rm import import_case
55K3719 --offline` imports from `./var/inbox`. `.github/workflows/ci.yml` runs migrations on a clean PostgreSQL,
checks for schema drift, runs the tests, runs Django's deployment checks, builds the image and starts the stack.
None of this has been executed yet: Docker and PostgreSQL are not installed here and the repository has no remote.

## Layout

`sources/` manifest, bounded fetcher, snapshot archive, dossier-page parser, importer, commands ·
`legislation/` document text and amendments · `proceedings/` plenary reports and votes · `reader/` pages ·
`manifests/` curated cases (TOML) · `tests/` · `docs/` · `openspec/` specifications and change history.

## Verified

2026-12-24, work items 1–2: 64 tests pass on SQLite in memory; the saved official page of 55K3719 imports to
5 Chamber documents and 1 Senate document with 10 calendar lines, `check_case` passes, and a second import reuses
the snapshot; the saved page of 55K3469 parses (5 documents, 7 authors on the amendment sheet); Django's
deployment checks pass in public mode.

2026-12-24, work item 3: 73 tests pass; the five saved PDFs of 55K3719 are read (French, Dutch and, on document
001 page 3, German columns) and the five passages pinned in the manifest are found on the stated page and in
the stated language. Three blocks of the amendment sheet stay "language not determined" (two signature lines
and a print number), as intended.

2026-12-24, work item 4: 83 tests pass; on the saved amendment sheet 55K3719004, amendment 1 (Van Quickenborne,
printed "(retiré)" / "(ingetrokken)") and amendment 2 (Loones) are read with target, instruction, proposed text
and justification in both languages, both sponsors link to the authors listed on the dossier page, and no
review item is raised. The review desk was exercised only through tests, not in a browser.
