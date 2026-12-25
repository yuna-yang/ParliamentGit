# Tasks

## 1. Stored counts

- [x] 1.1 Table for the counts with its migration; `makemigrations --check --dry-run` reports no change
- [x] 1.2 Builder on `compare_context` and `build_change_summary <legislature>`; tests: counts of a known pair, same text by statement, no text in a language, second run writes nothing, rebuilt after a version or code change
- [x] 1.3 `coverage <legislature>` printing the figures the page shows; test compares the two

## 2. Pages

- [x] 2.1 Block on the dossier overview and the comparison page (counts as links, limits, "not counted yet"); tests on both pages and on the wording rule
- [x] 2.2 Overview page of a legislature: coverage, compared dossiers (type filter, sort, language, pages), where bills stop; link from the start page; tests
- [x] 2.3 Start-page filters for printed status, type of main document and milestone dates; tests including refused values
- [x] 2.4 Stored counts in the dossier's JSON; test

## 3. Sample for the human reading

- [x] 3.1 `sample_comparisons <legislature> --out <file>`: reproducible, spread over types, refuses to overwrite; tests

## 3b. Found by the spot check

- [x] 3b.1 Heading of a renumbered or new article joined to its paragraph (engine diff-0.2); "only renumbered" counted, stored, shown and left out of the order; tests
- [x] 3b.2 Comparisons that do not start from the main document say so on the dossier and in the overview row; test
- [x] 3b.3 Limits reworded: a version may start or end in the wrong place; text run together in one printing is counted as reworded or added

## 4. Checks and documents

- [x] 4.1 Full test suite and `openspec validate add-change-overview` pass
- [x] 4.2 Run on the local database for legislature 56: migrate, build, coverage, pages through the test client; spot check of 8 sampled comparisons against the stored text; checklist written outside the repository
- [x] 4.3 README (status, layout, Verified with the numbers of the run), development plan (state of item 19), deployment notes (new commands)

## Workflow follow-up

- Archive the change so `openspec/specs/` is current.
- Commit on `feature/change-overview`; the pull request and its review are the owner's.
