# Tasks

## 1. Tests first

- [x] 1.1 `tests/pdf_builder.py`: `width()` (Helvetica widths from pdfminer), `words_at()` (each word shown on its own),
  `justified()` (a line spread from x0 to x1)
- [x] 1.2 `tests/test_pdftext_columns.py`: the 6 pt gutter of 56K1620001 p.481, a line close to the gutter
  (56K0266001 p.11), rivers in justified prose (a whole paragraph and four lines of twelve), a short band and the page
  gutter (56K0191004 p.4), two short aligned columns, sub-columns of a form, a list mark, a drawn rule, three language
  columns, a table read by rows (upright and turned), two columns of words, a page without columns. Done when they
  fail against 0.4 for the right reason (11 of 15 failed; the four guards passed); the version test moves here from
  `tests/test_pdftext_sideways.py`
- [x] 1.3 Cases found by the probes, each a test: footnote numbers, a list indent between two titles (56K0949009 p.1),
  a drawn rule with two lines (56K1914006 p.28), the colophon (56K1734001 p.2), an ordinary space at the cut
  (56K1847001 p.23), a wide space on a line alone (56K1621001 p.40), roman numbers as marks (56K1501006 p.3)
- [x] 1.4 Residual joined lines of the done-line probe (`var/probe/pdf3_joined.py`), each a test: rows of answers
  between questions (56K1036001 p.24), a label beside its answer under a heading (56K0569001 p.74), signatures side by
  side in each language (56K1089001 p.18), a line of codes is no figure (56K1178004 p.3); and one found by the
  regression rebuild: justified lines alone beside a dense table (56K1468001 p.25); and one found by reading the
  changed paragraphs of the sample: a mark with its sign set apart (56K1619009 p.1)

## 2. The extractor

- [x] 2.1 Rules (a) to (d) and (f): `_Unit`, `_page_gutters`, `_applies`, `_runs`, `_support`, `_own_gutters`,
  `_free_strips`, `_distinct`, `_without_marks`, `_sub_columns`, `_band_cells`; drawn rules (`drawn_boxes`, `_rules`)
  passed to `page_text`, turned with each set; `EXTRACTOR_VERSION` pdftext-0.5; module docstring
- [x] 2.2 Rule (e) tables, a commit of its own

## 3. Verify

- [x] 3.1 Probe of the regression pages, 0.4 (`var/probe/pdftext_04.py`) against the working tree, lines apart from
  PDFium as the check splits them and split at tabs (`var/probe/pdf3_cmp.py`)
- [x] 3.2 Random sample of real pages, two seeds of about 300 pages (`var/probe/pdf3_same.py`): lines apart before and
  after, and every paragraph of four lines or more of 0.4 still whole in one block
- [x] 3.3 On the work database: rebuild the regression dossiers of PDF-3, PDF-2 and PDF-1 with `--archive-only`, one at
  a time; snapshot count unchanged; `cross_check --check pdf-text` and `--check amendment-numbers` before and after
- [x] 3.4 Full test suite, `makemigrations --check --dry-run`, `openspec validate fix-pdftext-columns`
- [x] 3.5 README "Verified" and status, plan table row, deployment note
