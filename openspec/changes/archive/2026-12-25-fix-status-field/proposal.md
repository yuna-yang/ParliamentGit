## Why

208 of the 1,961 dossiers of legislature 56 hold a date (for example `09/06/2024`) where the status as printed (for example `AANGENOMEN KAMER`) should be, and none of the 208 has a submission date. The parser takes the first row of the page header that has no label for the status row. On these pages, mostly reports and lists, the Chamber prints no status row at all and prints the submission date in a row whose label cell is empty, so the date was stored as the status and the submission date was lost. Any count by status (work item 19) is wrong until this is fixed.

## What Changes

- The dossier-page parser reads a status only from lines that can be a status: a line that contains a digit or no letter stops the parse with an error. A date can no longer be stored as a status. A page that prints no status row gets an empty status.
- A header row with an empty label whose whole content is one date is read as the submission date, but only when the page confirms it: the page prints no labelled submission date, and the date equals the filing date the same page prints, with its label, for the dossier's own main document. Anything else stops the parse with an error.
- The parser version becomes `fiche-nl-0.5`.
- New command `manage.py reparse_pages <legislature>`: reads the stored copy of every dossier page again with the current parser, without any request. It writes a dossier only when the result differs from what is stored, one dossier per transaction through the same code as a page import, records a run with the parser version, leaves dossiers with a case file alone, and reports how many dossiers changed and in which fields. `--dry-run` only reports.
- The overview of a dossier whose last run was a re-parse says "Stored copy read again on" that date instead of "Last read on".
- The refresh period of `import_legislature` is counted from the last run that read the site, so a run made by `reparse_pages` neither counts as a reading nor hides an earlier one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `source-ingestion`: how the status and a date printed without a label are read from the dossier page.
- `legislature-import`: stored pages can be parsed again without a request; which runs count for the refresh period.
- `dossier-reader`: the overview says when a dossier's stored copy was read again, and does not present that as a reading of the site.

## Impact

`sources/fiche.py` (status row, parser version), `sources/importer.py` (the writing half of an import becomes callable on its own), `sources/bulk.py` (re-parse step, refresh period), new command `sources/management/commands/reparse_pages.py`, `reader/templates/reader/dossier.html` (one line), `tests/fiche_builder.py`, `tests/test_fiche.py`, `tests/test_bulk.py`, `README.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md`. No model or migration change, no new dependency. In the local database the 208 dossiers get an empty status and a submission date.
