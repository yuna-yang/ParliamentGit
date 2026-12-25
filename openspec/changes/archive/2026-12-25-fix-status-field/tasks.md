## 1. Parser

- [x] 1.1 Find the misread row on stored pages of affected and unaffected dossiers; count the page shapes
- [x] 1.2 Tests first: page builder options for the status row and the unlabelled date row; misread layout, corrected reading, no status, unexpected status line, unconfirmed date, labelled and unlabelled together
- [x] 1.3 Status lines validated; unlabelled date read as submission date only when confirmed; parser version `fiche-nl-0.5`

## 2. Re-parse from stored pages

- [x] 2.1 Tests first: changed, unchanged, case-file dossier skipped, second run changes nothing, dry run, unreadable stored page, missing archive file, no request made, refresh period after a re-parse
- [x] 2.2 `write_parsed` split out of `import_case`; `reparse_legislature` in `sources/bulk.py`; refresh period from the last live run
- [x] 2.3 Command `reparse_pages` with `--from`, `--to`, `--dry-run`, per-field report and log file

## 3. Checks

- [x] 3.1 Full test suite, `openspec validate fix-status-field`, `makemigrations --check --dry-run`
- [x] 3.2 Dry run, then real run on `var/dev.sqlite3` for legislature 56; counts before and after; second run changes nothing

## 4. Documents

- [x] 4.1 `README.md` (status paragraph, layout line, "Verified" entry with the run's numbers), `docs/DEPLOYMENT.md` (the command), `docs/DEVELOPMENT-PLAN.md` section 7.1 (State column, item 18)
