## 1. Tests first

- [x] 1.1 `tests/test_facts_dates.py`: the window (filing date, distribution date, between, 18 days before, 22 days before, distribution before filing, no distribution date), the conflict with both printed values and readings, Dutch and French that differ, one language only, the page search that does not find the date, a replacement cover, a missing stored page, the text search and the marker on their own
- [x] 1.2 Earlier expectations updated (`facts-rules-0.1`, summaries) in `tests/test_crosscheck.py`, `tests/test_crosscheck_conflict.py`

## 2. Implementation

- [x] 2.1 `crosscheck/facts.py`: COVER pdf-cover-0.2 with the replacement marker; PAGE_SEARCH page-search-0.1 `page_dates`; the window
- [x] 2.2 `crosscheck/rules/facts.py` (facts-rules-0.3): verdict, detail, printed values, inputs
- [x] 2.3 `crosscheck/about.py`: the document-facts entry; `reader/checks.py`: the distribution date and the replacement mark in the answer of a method

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-facts-cover-date`; `makemigrations --check --dry-run`
- [x] 3.2 `cross_check 56 --check document-facts` on the work copy; every remaining row listed; the window measured on halves
- [x] 3.3 README "Verified" entry, DEVELOPMENT-PLAN 7.1 row
