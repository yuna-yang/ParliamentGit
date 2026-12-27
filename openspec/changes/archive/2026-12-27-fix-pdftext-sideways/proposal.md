# Proposal

## Why

The cross-check of the text read from each PDF (pdf-text) compares the stored text with a second reading by PDFium.
Its diagnosis on legislature 56 found that sideways text is stored backwards (pattern pdf:T2, 52 rows: 49 disagree,
3 within tolerance; 61 rows touched in 55 documents, 275,267 lines). Landscape tables are printed on portrait pages
with their letters turned 90 degrees counter-clockwise (56K0651001 pp.8-14, the table of electoral cantons). pdfplumber
reads every letter that is not upright from top to bottom, so each word comes out reversed ("TNASOPMOC" for "COMPOSANT",
"mlasleiV" for "Vielsalm"), and the line step of `legislation/pdftext.py` then groups the turned words by their height on the page,
which for turned text is the place along the line: cells of different rows and lines are mixed.

## What Changes

- The painted letters of a page are split by how far they are turned: the direction of the baseline in each letter's
  matrix (text matrix times the current transformation matrix), to the nearest quarter turn. pdfplumber's `upright`
  cannot be used: it counts a letter turned 180 degrees as upright and does not tell 90 from 270.
- The upright set is read exactly as before, so a page without turned letters gives the same blocks.
- Each turned set is moved into its own reading frame (the page turned back, so that those letters stand upright),
  read there by the same word, line, band, column and paragraph steps, and its blocks follow the page's upright
  blocks, bands numbered on. Each block's box is turned back onto the page, and the block is marked with its rotation
  (`BlockRec.rotation`: 0, 90, 180 or 270).
- A mirrored letter (negative determinant) is no quarter turn of upright text: it stays with the upright letters, as
  before.
- `EXTRACTOR_VERSION` becomes `pdftext-0.4`, so every bulk step reads its documents again on the next rebuild.
- The test PDF builder can draw a line turned through the text matrix or through the current transformation matrix,
  placed in its reading frame.

The check's own reading (PDFium, `crosscheck/pdfwords.py`) learns none of this.

## Capabilities

### Modified Capabilities

- `document-text`: sideways text is read in its own direction.

## Impact

`legislation/pdftext.py`, `tests/pdf_builder.py`, the new `tests/test_pdftext_sideways.py` (the version test moves
there from `tests/test_pdftext_painted.py`), README, the development plan, the deployment notes. No migration: the
rotation mark is not stored (a stored mark needs a field on `TextBlock`, its migration and `legislation/handlers.py`,
outside this item). Every stored text of a bulk dossier is out of date until it is read again from the archive; the
full rebuild is checkpoint CP-1 of the fix plan, after PDF-8.
