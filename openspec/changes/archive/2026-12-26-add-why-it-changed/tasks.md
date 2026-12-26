## 1. Readers

- [x] 1.1 `legislation/passages.py` (`passages-0.1`): article headings, passages, the article a paragraph stands under, articles counted per division
- [x] 1.2 `legislation/sections.py` (`sections-0.2`): the printed parts of a main document; article headings in the memorandum counted as not read
- [x] 1.3 `legislation/reports.py` (`reports-0.1`): reading, parts, passages and vote sentences of a committee report
- [x] 1.4 Tests of the pure readers (`tests/test_passages_sections.py`) with written blocks

## 2. Storage, numbering and commands

- [x] 2.1 `DiscussionReading`, `DocumentSection`, `Passage`, `VoteSentence`, `DiscussedCount`; migration `legislation.0010`
- [x] 2.2 `legislation/discussion.py`: store a reading, whose numbering a part follows, state of a reading
- [x] 2.3 `legislation/bulkreports.py` and `import_reports` (plan, run, archive first, one document per transaction, log, exit status)
- [x] 2.4 `read_discussion` (reads without a request, counts per compared dossier)
- [x] 2.5 Trial: 18 reports through the bounded fetcher (`read_document`), 2 more with `import_reports 56 --limit 2`; read rate in README

## 3. Pages

- [x] 3.1 The collapsed line "Printed under this article number" under a changed paragraph; measured on the three largest comparisons
- [x] 3.2 The change inspector: passages with their start and words on the draft's numbering
- [x] 3.3 Discussion page and passage page; tab
- [x] 3.4 Coverage figures; search label and statement for reports
- [x] 3.5 `deploy_check` names the step

## 4. Data and cross-check

- [x] 4.1 `/downloads/passages.csv`, `/downloads/committee_votes.csv`, two paged JSON lists, `docs/API.md`
- [x] 4.2 Cross-check `document-parts` against the PDF bookmarks; migration `crosscheck.0003`
- [x] 4.3 Tests built from documents (`tests/discussion_builder.py`, `tests/test_discussion.py`)

## 5. Documents

- [x] 5.1 README (status, layout, Verified), plan row 28, runbook section "Reading the committee reports"
- [x] 5.2 Reading by hand of about 30 reports before anything is shown: not done, left to the owner (it needs a person)
- [x] 5.3 Full fetch of the remaining reports (about 91 minutes): not done, left to the main session after merge
