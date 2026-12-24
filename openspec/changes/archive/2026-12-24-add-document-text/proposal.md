## Why

The dossier page only lists documents. To show what an amendment says, or how a text changed, the application needs the words of each PDF, tied to a place on a page that a reader can open and check.

## What Changes

- New source kind `pdf` in the manifest (with the three-digit document number it belongs to); the PDF is snapshotted like any other source.
- Text extraction with pdfplumber (MIT licence) into blocks: page, horizontal band, column, paragraph, with coordinates, a language label (French, Dutch, German or "not determined") and an anchor such as `p3-7`.
- Columns are found from word positions per band, because Chamber documents mix two- and three-column passages with centred and full-width lines.
- Page headers and footers are kept apart from body text. PDFs without a text layer are refused (no OCR).
- New manifest expectation `[[expect.text]]`: a passage must be found in a given document, page and language.
- Reader page `/d/<dossier>/doc/<number>/` showing the text as printed, side by side, with anchors.

## Capabilities

### New Capabilities

- `document-text`: extraction, storage, checking and display of PDF text.

### Modified Capabilities

None.

## Impact

New app code in `legislation/` (models, `pdftext.py`, `handlers.py`, migration), `reader/` (view, template), manifest of 55K3719 (five PDFs), tests with a small PDF builder. New dependency: pdfplumber.
