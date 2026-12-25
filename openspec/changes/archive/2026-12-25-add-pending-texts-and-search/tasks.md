# Tasks

## 1. Texts of pending bills

- [x] 1.1 Tests first: scope `main` stores the main document of dossiers without an adopted text, in the stated order, leaves the default scope unchanged, counts current texts as fresh, skips case-file dossiers, honours the limit as a number of requests, and reports the plan
- [x] 1.2 `import_texts(..., scope="main")`, the plan and the order in `legislation/bulktexts.py`; `--scope` and the announcement in the command
- [x] 1.3 Live trial of at most 15 documents on the local database copy; numbers recorded

## 2. Search

- [x] 2.1 Tests first for the query parser (words, phrases, minus, OR, refusals)
- [x] 2.2 Model `BlockSearch`, `DocumentText.search_version`, migration with the GIN index guarded by vendor; `makemigrations --check` on SQLite and PostgreSQL
- [x] 2.3 `legislation/searchindex.py` and `build_search_index` (resumable, progress, `--rebuild`); indexing when a text is stored; tests that run on PostgreSQL and are skipped with a reason on SQLite
- [x] 2.4 `reader/search.py`: back end choice in one function, passages, filters, paging, cap, coverage statement, index-not-built notice; shared tests on both databases; PostgreSQL-only tests for word forms, language configuration, joined line-end words, ranking
- [x] 2.5 Page `/search/`, header link, search form on the start page

## 3. Topics

- [x] 3.1 Tests first: list with counts and coverage, page per descriptor with type, status, last calendar line and comparison, unknown descriptor is not found, labels escaped
- [x] 3.2 `reader/topics.py`, templates, addresses, descriptors on the dossier overview

## 4. Verify and document

- [x] 4.1 Full test suite on SQLite and on a local PostgreSQL; `openspec validate`; `makemigrations --check --dry-run`
- [x] 4.2 Migration and pages exercised on the local database copy; timings of five queries recorded
- [x] 4.3 README (status, layout, Verified), `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md` row 23
