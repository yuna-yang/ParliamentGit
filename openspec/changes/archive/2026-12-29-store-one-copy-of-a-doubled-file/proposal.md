## Why

The Chamber's file of 56K1538001 holds the whole document twice (pages 1 to 164 and again from page 165). The stored
text holds both copies, so the dossier page shows the bill twice over, the version and part checks find two bills, and
the second copy's cover is read as a heading of a bill. The defect is in the source; the site should read it once and
say so.

## What Changes

- A file whose second half holds the words of its first half, page for page (0.95 or more of the words, and no page
  unlike its counterpart), has only the first copy stored; the text record names the page the second copy starts on,
  and the site shows the note "the file holds the document twice from page N; the second copy is not stored"
  (`pdftext-0.9`).
- The pdf-text check confirms the second copy with PDFium's own text, compared by its own code, and compares the first
  copy only; when PDFium does not confirm it, the row disagrees (`text-rules-0.3`).
- The checks that read the file with PDFium see the first copy only: the bookmarks of version-bounds
  (`bookmarks-0.2`) and document-parts (`bookmark-parts-0.2`), and the heading counter of amendment sheets
  (its pages; the counter is unchanged).
- Document page, XML, JSON, release page and the documents download say that the second copy is not stored.
- Not used: the file's bookmarks as a sign of a second copy on their own (see design: they would have cut a committee
  report that is not doubled).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `document-text`: a doubled file is stored once, with a note.
- `extraction-cross-check`: the second copy is confirmed by PDFium and left out; PDFium readings see the first copy.
- `document-xml`: the XML of such a text names the page of the second copy.
- `releases-api`: the JSON and release page say the second copy is not stored.
- `data-downloads`: the documents file has a column for the second copy.

## Impact

`legislation/pdftext.py`, `handlers.py`, `bulktexts.py`, `models.py` (migration 0013), `xmldoc.py` and the schema;
`crosscheck/rules/text.py`, `rules/bounds.py`, `rules/parts.py`, `rules/sheets.py`, `about.py`; `releases/export.py`,
`datasets.py`; templates; `docs/API.md`. A new extractor version: every text is read again at the next full rebuild
(checkpoint CP-1). No request to any site.
