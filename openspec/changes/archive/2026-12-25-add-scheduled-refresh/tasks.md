## 1. Data model

- [x] 1.1 Tests first: the lock (second open run refused on the database), review item without a dossier not duplicated
- [x] 1.2 `RefreshRun`, `ChangeEvent`, `Dossier.page_checked_at`, `ReviewItem` without dossier or import run; migration `sources/0005`; read-only admin for runs and events

## 2. The run

- [x] 2.1 Tests first (offline, fake site): unchanged page adds nothing; changed status gives one event with before and after; new document listed; new dossier number and a gap filled; final-status dossier not fetched; budget respected and oldest first; case-file dossier skipped; parser failure leaves the dossier untouched, opens a review item, the run continues and exits non-zero; second run creates no events; re-parse creates no events; stale parser rows give no false event
- [x] 2.2 `sources/refresh.py`: final-status rule, candidates, budget, page step, events from rows before and after, failure handling, review items
- [x] 2.3 Text step: `allow_request` and `around_store` on the per-document step of `legislation/bulktexts.py`; text and version events; owed texts; change summary when installed
- [x] 2.4 Refresh period of `import_legislature` counts a check by the refresh; page imports leave `refresh-*` review items alone

## 3. Command, lock and check-in

- [x] 3.1 Tests first: lock prevents overlap, stale lock reported with its age and cleared only by the option; check-in called at start and end, its failure does not fail the run, refused for a non-https or source host
- [x] 3.2 `sources/checkin.py`, settings `REFRESH_MAX_REQUESTS` and `REFRESH_CHECKIN_URL`, command `refresh` with its options, log file and exit status

## 4. Pages

- [x] 4.1 Tests first: recent changes render, page and filter; changed since the last run; overview block and "found unchanged" line; unknown parameter refused
- [x] 4.2 `reader/recent.py`, templates, URLs, navigation link, overview

## 5. Operating files and documents

- [x] 5.1 `docs/deploy/parliamentgit-refresh.service` and `.timer`; "Nightly refresh" in `docs/DEPLOYMENT.md`; `.env.example`
- [x] 5.2 `README.md` (status, layout, "Verified"), `docs/DEVELOPMENT-PLAN.md` (item 22 state, section 3 on review items)

## 6. Checks

- [x] 6.1 Full test suite, `openspec validate add-scheduled-refresh`, `makemigrations --check --dry-run`
- [x] 6.2 Migrate the local database copy; count final and open dossiers with the rule; live trial of at most 20 requests on legislature 56; open the pages through the test client; record the numbers
