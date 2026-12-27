# Tasks

## 1. Tests first

- [x] 1.1 `tests/pdf_builder.py`: `turned()`, a line turned 90, 180 or 270 degrees through `Tm` or `cm`, placed in its
  reading frame
- [x] 1.2 `tests/test_pdftext_sideways.py`: a turned table in rows and columns (3 turns x 2 ways), the upright blocks
  unchanged and first, bands numbered on, before the next page, a margin label, the box on the page, italic and
  mirrored letters upright, a page without turned letters. Done when they fail for the right reason (no `rotation`,
  version 0.3); the version test moves here from `tests/test_pdftext_painted.py`

## 2. The extractor

- [x] 2.1 `turn_of`, `_turned`, `_unturned`, `_words`, `page_text` in `legislation/pdftext.py`; `extract_blocks` reads
  each page through `page_text`; `BlockRec.rotation`
- [x] 2.2 `EXTRACTOR_VERSION` pdftext-0.4; module docstring states the rule and its limits
- [x] 2.3 Turned sets have no header or footer (found by the probe: 36 table rows of 56K0530004 at the page's side were
  taken as running in the turned frame); test first (`test_turned_text_at_the_edge_of_the_sheet_is_body`)
- [x] 2.4 Each rule switched off in turn makes a test fail (`var/probe/pdf2_mutate.py`)

## 3. Verify

- [x] 3.1 Probe of the regression documents against the archive, 0.3 and 0.4 (`var/probe/pdf2_check.py`), the lines
  still apart by rotation and columns, the touched documents for reversed lines (`var/probe/pdf2_backwards.py`), and
  pages without turned letters byte for byte (`var/probe/pdf2_same.py`)
- [x] 3.2 On the work database: cross-check pdf-text of the regression dossiers before; rebuild them with
  `--archive-only`; every text on pdftext-0.4; cross-check again; the PDF-1 cases not worse
- [x] 3.3 Full test suite, `makemigrations --check --dry-run`, `openspec validate fix-pdftext-sideways`
- [x] 3.4 README "Verified" and status, plan table row, deployment note
