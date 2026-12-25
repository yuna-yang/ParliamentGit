## Why

Every import is started by hand, and a stored dossier page is not compared with the Chamber's site again. A site that follows a running legislature goes stale within days: on 2026-12-25 the local database held 1,961 dossiers of legislature 56, of which 1,614 are not final by the rule below. Nothing records what changed between two readings, so neither a "what is new" page nor the feeds of work item 27 have anything to read from. Work item 22 of `docs/DEVELOPMENT-PLAN.md` (sections 7.2 and 7.3) is the decided design; this change builds it.

## What Changes

- New command `manage.py refresh <legislature>`: one run that an operator or a timer starts. In order, each step bounded by one budget of requests for the whole run: texts owed from an earlier run; dossier numbers that are not stored (those just below the highest stored number, then upward until a row of numbers does not exist); stored dossiers whose printed status is not final, the one checked longest ago first. A dossier with a case file is never touched.
- A page whose content digest equals the stored one adds no snapshot and no import run; only the moment it was checked is recorded (`Dossier.page_checked_at`, shown on the overview). A page that differs in bytes while every record read in it equals the stored rows keeps its copy and likewise adds no import run and no event.
- A page that changed is parsed and written through the existing write path, one dossier per transaction; the main document and adopted texts it lists are then read with the existing text step, and the versions found by software are rebuilt. The change summary of work item 19 is run for the dossiers touched when that code is installed.
- New table `ChangeEvent`: what changed, derived from the stored rows before and after each write (new dossier, new document listed, status changed, milestone date added, calendar line added, text stored, version found, version changed, and "other change on the dossier page" for everything else), with the values before and after as printed, the snapshot that shows it, the run and the time.
- New table `RefreshRun`: one row per run (start, end, last sign of life, requests made, counts per step, problems, what stopped it, the error), listed read-only on the review desk. The open row is the lock: two runs cannot overlap, a run that never ended is reported with its age, and `--clear-stale-lock` closes it.
- A step that fails (a page the parser refuses, a request that fails, a text that cannot be read, counts that do not add up) leaves that dossier or document as it was, keeps the saved copy, opens a review item and the run goes on; the command exits with an error when anything failed.
- Check-in monitor: when `REFRESH_CHECKIN_URL` is set, the command requests `<url>/start` at the beginning and `<url>` or `<url>/fail` at the end, through a separate small client that talks to that one host only, over https, and sends nothing about the run.
- Public pages "Recent changes" (`/changes/`, paged, newest first, filter by kind or dossier) and "Changed since the last run" (`/changes/latest/`), and a "Recent changes" block on the dossier overview. Versions found by software carry the existing warning.
- Operating files, documentation until a server exists: `docs/deploy/parliamentgit-refresh.service` and `.timer`, a "Nightly refresh" section in `docs/DEPLOYMENT.md`, `REFRESH_*` settings in `.env.example`.
- `ReviewItem` may exist without a dossier (a number that is not stored yet) and without an import run.

Not in this change: feeds (work item 27), backups and the deployment walk-through (work item 21), plenary sittings held since the last run (the vote reader is work item 25), conditional requests.

## Capabilities

### New Capabilities

- `scheduled-refresh`: the nightly run, what it asks the site for, the record of changes and of runs, the lock, the check-in and the public pages.

### Modified Capabilities

- `editorial-review`: the refresh opens review items for a failed step, also for a number that has no dossier yet; a page import no longer marks those items as gone.
- `legislature-import`: a check by the refresh counts as a reading for the refresh period of the bulk import.
- `dossier-reader`: the overview says when the page was last compared with the site and lists the dossier's recent changes.
- `runtime-environment`: the check-in address is validated at startup.

## Impact

New: `sources/refresh.py`, `sources/checkin.py`, `sources/management/commands/refresh.py`, migration `sources/0005`, `reader/recent.py`, three templates, `docs/deploy/`, `tests/test_refresh.py`. Changed: `sources/models.py` (two tables, one field, review item), `sources/admin.py`, `sources/review.py`, `sources/bulk.py` (refresh period), `legislation/bulktexts.py` (the per-document step takes two optional arguments), `parliamentgit/settings.py`, `reader/urls.py`, `reader/views.py`, `reader/templates/reader/base.html` and `dossier.html`, `.env.example`, `README.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md`. No new dependency.
