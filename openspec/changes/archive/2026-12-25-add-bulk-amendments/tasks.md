## 1. Trial and reader

- [x] 1.1 Fetch 20 sheets of legislature 56 through the bounded fetcher (20 requests), store text and copy
- [x] 1.2 Measure the existing reader on them and record what it gets wrong
- [x] 1.3 Rewrite `legislation/amendments.py` as a per-column state machine (`amendments-0.2`) with closed failure kinds
- [x] 1.4 Fixtures for each layout found in the trial, built with a block builder in `tests/test_amendment_reader.py`
- [x] 1.5 Check the three case-file amendments of legislature 55 read the same (sponsors, withdrawal, proposed text)

## 2. Storage and command

- [x] 2.1 `Amendment.origin`, `not_read`, `parent_number`; part roles `marker` and `footnote`; `SheetReading`; migration
- [x] 2.2 `store_sheet` shared by the case import and the bulk step; no review items for bulk sheets
- [x] 2.3 `after_text` hook in `bulktexts.read_document`
- [x] 2.4 `legislation/bulkamendments.py`: plan, run, reread without a request, limit, stop rules, curated check
- [x] 2.5 Command `import_amendments` with `--dry-run`, `--limit`, `--from`, `--to`, log and exit status
- [x] 2.6 Tests in `tests/test_bulkamendments.py`

## 3. Pages

- [x] 3.1 Amendments page: software warning, markers, footnotes, signatures, official PDF, list of what was not read
- [x] 3.2 `matching.ProposedIndex`; amendment lines under changed paragraphs of the comparison; inspector says who read the amendment
- [x] 3.3 Measure the comparison of 56K0909 with and without matching
- [x] 3.4 Coverage figures for sheets and for dossiers with a comparison and read amendments
- [x] 3.5 Tests in `tests/test_amendment_pages.py`

## 4. Data and refresh

- [x] 4.1 `/downloads/amendments.csv`, `/api/v1/dossiers/<code>/amendments/`, new fields in the dossier JSON, `docs/API.md`
- [x] 4.2 Refresh reads the sheets of a written dossier; tests
- [ ] 4.3 Change event kind "amendment read": not done (needs a migration and a rule for re-reads; the stored text of the sheet is recorded as "text stored")

## 5. Documentation and checks

- [x] 5.1 README (status, verified entry with the trial figures, layout), `docs/DEVELOPMENT-PLAN.md` row 24, `docs/DEPLOYMENT.md`
- [x] 5.2 Full test suite, `openspec validate`, `makemigrations --check --dry-run`
- [x] 5.3 Read the 20 trial sheets into the local database copy and open the pages
- [ ] 5.4 Full fetch of legislature 56 (about 784 requests): left to the owner after merge
