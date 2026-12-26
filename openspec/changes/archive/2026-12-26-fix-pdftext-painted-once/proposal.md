# Proposal

## Why

The cross-check of the text read from each PDF (pdf-text) compares the stored text with a second reading by PDFium.
Its diagnosis on legislature 56 found two general faults in the first reader (`legislation/pdftext.py`), which
everything else reads:

- **Letters drawn twice are stored twice** (pattern pdf:T4, 503 rows: 22 disagree, 481 within tolerance). A file
  draws a glyph two or three times at almost the same place for a bold effect: "DOC 56 1619/001 55" for page 5,
  "IIImmmppprrriiimmmeeerrriiieee" in a colophon, a heading of 18 H's. pdfminer keeps every copy.
- **Text that is not on the printed page is stored** (pattern pdf:T5, 20 rows: 18 disagree, 2 within tolerance).
  56K1508001 pp. 31-37 hold the previous page of a comparison table at x = -519, so four columns are stored where two
  are printed. The amendment sheets 56K1243003, 006 and 010 hold a pasted annex whose lower part is clipped away:
  "Nr. 8 van de heer Van Quickenborne" is stored although no reader of the page sees it, and the amendment reader then
  records a phantom amendment 8 (the reader's side of amd:A8).

## What Changes

- Before the words of a page are made, only the letters a reader of the printed page sees are kept, each once:
  - a letter that is never painted is dropped: text render mode 3; outside the clipping area in force (each
    clipping path by its bounding box, and the box of each form, through q/Q and into forms); or filled in white,
    with no stroke, where only the white page lies under it;
  - a letter whose centre lies outside the CropBox, with a margin of 2 pt, is dropped;
  - a letter drawn again within 1 pt (and half its width) of a letter already kept, with the same text, font, size and direction, is kept
    once. The plan named pdfplumber's `dedupe_chars(tolerance=1)`; it clusters positions transitively and merged
    distinct letters of rotated tables (design), so the same rule is measured directly against the letters kept.
- `EXTRACTOR_VERSION` becomes `pdftext-0.3`, so every bulk step reads its documents again on the next rebuild.
- The test PDF builder can draw raw operators (render mode, colour, clipping paths, filled boxes), a CropBox and form
  XObjects.

The check's own reading (PDFium, `crosscheck/pdfwords.py`) learns none of these rules: that is work item PDF-7.

## Capabilities

### Modified Capabilities

- `document-text`: the stored text holds only painted letters, each once.

## Impact

`legislation/pdftext.py`, `tests/pdf_builder.py`, the new `tests/test_pdftext_painted.py`, README, the development
plan. No migration. Every stored text of a bulk dossier is out of date until it is read again from the archive
(`import_texts`, `import_amendments`, `import_reports` with `--archive-only`); the full rebuild is checkpoint CP-1 of
the fix plan, after PDF-8.
