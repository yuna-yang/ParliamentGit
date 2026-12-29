# Tasks

## 1. Before

- [x] 1.1 Rebuild offline on the work copy the regression dossiers of PDF-1, PDF-2 and PDF-7 with the current main reader (pdftext-0.4)
- [x] 1.2 Run `cross_check 56 --dossier <code> --check pdf-text --check amendment-numbers` on each with the current check, and keep the totals

## 2. Tests first

- [x] 2.1 `tests/pdf_builder.py`: an optional extra font (a Type0 Identity-H font with no ToUnicode, for a coded passage)
- [x] 2.2 `tests/test_pdfwords.py`: painted letters (render mode 3, off-page, clipped in the page and in a form, white on white and on a dark shape, copies, ligatures), map-error glyphs, U+0002, overlapping letters (a footer half over a page number, kerned pairs), table cells
- [x] 2.3 pdf-text rules: not-text areas left out of both counts, (cid:N) codes, `coded-font`, `overlapping-layers`, no share tolerance
- [x] 2.4 Heading counter: a heading after U+0002
- [x] 2.5 The end-to-end not-text test that waits for PDF-6 (skipped until the first way stores the role `not-text`)

## 3. Code

- [x] 3.1 `crosscheck/pdfwords.py`: `read_document`, painted filter, copies, coded glyphs, not-text areas, overlap spots, `lines()`; docstring; `READER` pdfium-text-0.2
- [x] 3.2 `crosscheck/sheets.py`: lines split at U+0002; `COUNTER` heading-count-0.2
- [x] 3.3 `crosscheck/rules/text.py`: not-text and (cid:N) left out, layered lines, two reason classes, tolerances 0, `COVER_PAGES` as measured (kept at 2: 94 of 5,355 lines of pages 1-2 in 70 documents still do not stand as runs), `RULES` text-rules-0.2
- [x] 3.4 `crosscheck/about.py`: pdf-text and amendment-numbers entries

## 4. Verify

- [x] 4.1 Full test suite, `makemigrations --check --dry-run`, `openspec validate fix-pdfwords-check-side`
- [x] 4.2 Old against new second reading: same letters on a random sample of pages from agree rows
- [x] 4.3 After: `cross_check` on the same dossiers; every new disagreement diagnosed as a pattern
- [x] 4.4 The overlap rule on the T7 documents, and no overlap spot on a sample of agree rows (fix plan section 8.4)

## 5. Docs

- [x] 5.1 README "Verified" entry with numbers from the run, status paragraph
- [x] 5.2 docs/DEVELOPMENT-PLAN.md 7.1: PDF-7 row, "Built, waits for PDF-6"
- [x] 5.3 docs/DEPLOYMENT.md: what the new versions recompute
- [x] 5.4 Archive the change
