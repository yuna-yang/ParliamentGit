## Why

txt`) confirmed defects that would let wrong records into the database: a page cut off mid-download was accepted and then caused documents to be deleted; rows of the dossier page landed on the wrong document; the "unchanged page" test never matched on live pages because the Chamber's server appends a per-request script; snapshots could be changed through bulk queries; offline copies claimed today's date. Later work items build on this layer, so it is fixed first.

## What Changes

- Dossier-page parser 0.2: refuses a page without its closing link; keeps every printed row (unknown rows, linked documents, stage rows); keeps the full printed document code (Chamber and Senate); reads sub-documents that have no PDF; reads the procedure calendar.
- Snapshots: a second "content digest" that ignores the server's per-request script decides whether a page changed; origin, kind, final URL and a rights note are recorded; the retrieval time of an editor-supplied copy comes from the manifest; parser versions move to a record of each import run; bulk update/delete are refused in code and, on PostgreSQL, by a database trigger; archived bytes are verified against their digest when read.
- Import: all sources of a case are fetched and parsed first, then written in one transaction. Source kinds are handled by registered handlers so later items add PDFs and plenary reports without touching the core.
- Fetching: incomplete responses, non-default ports and malformed URLs are refused; the four host names of the Chamber share one waiting time; a wall-clock limit; the user agent states only what is true and carries a contact when configured.
- Manifest: unknown keys are refused; an offline file needs its retrieval time; exactly one dossier page per case; `check_case` fails when nothing was checked.
- Runtime: Python pinned to 3.13; database URL options passed or refused, never dropped; public mode (`DJANGO_HTTPS=1`) with https redirect, HSTS, secure cookies and refusal of a placeholder secret; a content security policy; static files through WhiteNoise; admin, sessions and CSRF middleware installed for the coming review desk; compose with one-shot migrate and import services, a read-only archive for the web process and an optional TLS proxy; CI builds the image, starts the stack and runs deployment checks.
- Reader: index page, shared stylesheet, procedure calendar, and an honest source line ("copy supplied by an editor, taken on ...").

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `source-ingestion`: stricter manifest, fetch, snapshot and extraction rules (see deltas).
- `dossier-reader`: index, calendar and provenance wording.
- `runtime-environment`: public-mode security, pinned runtime, container smoke test.

## Impact

`sources/` (all modules, migration regenerated: the schema was never deployed), `reader/`, `parliamentgit/settings.py`, `dburl.py`, `Dockerfile`, `docker-compose.yml`, CI workflow, tests, manifest of 55K3719. New dependency: whitenoise.
