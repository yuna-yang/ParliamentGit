## 1. Tests first

- [x] 1.1 `tests/test_bulkvotes_date.py`: an s78-shaped report (date line 27 November, list 28 November, closing line "gesloten op vrijdag 28 november om 13.42 uur") is read, stored under the listed date with `report_dated`, 0 votes, not refused
- [x] 1.2 Refused, with the closing date named: a different day; a wrong weekday; a printed year that is not the listed year; two dated closing lines that differ; a malformed closing date
- [x] 1.3 Refused: the listed date only in "Volgende vergadering …"; only in a speech; no closing line at all (the message of the existing test stays)
- [x] 1.4 A closing line without "op", with a year, is read
- [x] 1.5 The migration step: a listing refused for a date mismatch is read again from the archive by `--archive-only` with no request; another refusal still waits
- [x] 1.6 The sitting page shows both dates

## 2. Implementation

- [x] 2.1 `proceedings/bulkvotes.py`: closing-line rule in `_refusal`; `store_sitting` stores `report_dated`
- [x] 2.2 `proceedings/models.py` and migration 0005 (field, help text, the re-read step)
- [x] 2.3 `reader/templates/reader/sitting.html`; `releases/datasets.py` column texts; `docs/API.md`

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-sitting-report-date`; `makemigrations --check --dry-run`
- [x] 3.2 The rule over the 158 stored reports: only s78 changes
- [x] 3.3 On the work copy: `migrate`, `import_votes 56 --archive-only`, `match_names 56`, `cross_check 56 --check vote-numbers --check vote-totals`
- [x] 3.4 README "Verified" entry, DEVELOPMENT-PLAN 7.1 row, DEPLOYMENT if a command changes
