# Tasks

## 1. Tests first

- [x] 1.1 `tests/test_archive_only.py`: with the fetcher replaced by one that fails the test, each of the three steps
  leaves the documents without a copy waiting and unchanged, reads archived copies after a new extractor or reader,
  counts a kept answer that is not a PDF as a request in the dry run and as waiting in the run, and refuses
  `--refetch-unreadable`. The commands print the waiting count. Done when the tests fail for the right reason
  (`plan_adopted` missing, `archive_only` unknown, and the sheet planner counting a maintenance page as archived).

## 2. The switch

- [x] 2.1 `bulktexts.import_texts(archive_only=...)` for both scopes; no limit message when the switch made the waiting
- [x] 2.2 `bulkamendments.import_amendments` and `bulkreports.import_reports`: `archive_only`, `waiting`, and
  `"no-budget"` counted before the outcomes
- [x] 2.3 `--archive-only` for the three commands, refused together with `--refetch-unreadable`

## 3. The plans

- [x] 3.1 `plan_adopted`, `plan` and `_where_from` in `bulktexts`; `--dry-run` for `import_texts`
- [x] 3.2 `archived_pdf` used by the sheet and report planners; `archive_only` keeps requests off the limit in the plan

## 4. Verify

- [x] 4.1 Full test suite, `makemigrations --check --dry-run`, `openspec validate add-archive-only-rebuild`
- [x] 4.2 On the work database `var/wt/fix.sqlite3`, with the fetcher refused, run each command with `--archive-only
  --dry-run`, then with `--archive-only` alone. Record the fetcher calls, the snapshot rows, the log lines with a
  request, and the waiting count against the dry run's request count.
- [x] 4.3 README "Verified", `docs/DEPLOYMENT.md` runbook lines, and the plan table
