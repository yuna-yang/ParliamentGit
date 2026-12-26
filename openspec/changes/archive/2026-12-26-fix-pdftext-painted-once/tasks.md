# Tasks

## 1. Tests first

- [x] 1.1 `tests/pdf_builder.py`: raw operators, a CropBox and form XObjects; existing calls unchanged
- [x] 1.2 `tests/test_pdftext_painted.py`: overprint, outside the page and the CropBox, render modes 3 and 7 with the
  advance kept, clipping (nested, restored by Q, forms), white on white and on a dark box, stroked white, shading.
  Done when they fail for the right reason (`painted_page` missing)

## 2. The extractor

- [x] 2.1 `Interpreter` and `Device` in `legislation/pdftext.py`; `painted_page`; `extract_blocks` reads words from it
- [x] 2.2 `EXTRACTOR_VERSION` pdftext-0.3; module docstring states the rules and their limits
- [x] 2.3 Duplicates by `_once`, measured against the letters kept (pdfplumber's `dedupe_chars` chains letters of
  rotated tables: found by the first rebuild, test added first)
- [x] 2.4 After review: mode 7 kept (by the PDF standard its letters become the clip; no mode-7 letter in the corpus
  probed, the 56K1225001 gradient headings are taken by the clip and repeat rules), the duplicate distance bounded by
  half the letter's width, mode 3 and 7 counted on the regression texts and a random sample (none found)
- [x] 2.6 Second review: the CropBox test moved into the device, in pdfminer's device space (rotated pages with an
  off-centre CropBox lost visible letters at 90 and 180 degrees); lines stroked in a colour other than white count as
  ground, segment by segment; tests first (`test_the_crop_box_of_a_rotated_page_is_where_its_letters_are`,
  `test_a_crop_box_outside_the_media_box_shows_nothing`, `test_white_text_on_a_dark_stroked_bar_is_stored`,
  `test_white_text_inside_a_thin_frame_is_not_stored`); the
  regression texts read again by the committed and the new code compared (`var/probe/pdf1_review.py`)
- [x] 2.5 Each rule switched off in turn makes a test fail (`var/probe/pdf1_mutate.py`)

## 3. Verify

- [x] 3.1 Probe of the regression pages against the archive, before and after (`var/probe/pdf1.py`)
- [x] 3.2 On the work database: cross-check pdf-text of the regression dossiers before; rebuild them with
  `--archive-only` (`import_texts` both scopes, `import_amendments`, `import_reports`); every text on pdftext-0.3;
  cross-check again
- [x] 3.3 Full test suite, `makemigrations --check --dry-run`, `openspec validate fix-pdftext-painted-once`
- [x] 3.4 README "Verified" and status, plan table row
