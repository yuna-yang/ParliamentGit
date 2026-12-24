## Why

The text read from PDFs should exist in a documented, checkable exchange form, and the reader page should be produced from that form rather than from database rows directly. Documents also point at each other ("the adopted text is identical to DOC 55 3719/001, p. 3"); a reader should be able to follow that.

## What Changes

- Project XML per document (page, band, column, block, line), with the source address and digest, built from the stored blocks and validated against a Relax NG schema before it is stored.
- References of the printed form `(DOC 55 3719/001, p. 3)` / `blz.` are marked up with a status: resolved, document not imported, no such page, or other dossier. References that cannot be opened in the same dossier open a review item.
- An XSLT 1.0 stylesheet renders the XML to the HTML of the document page at import time. The XML parser resolves no entities and loads no DTD; the transform has no file or network access.
- The document page shows the XSLT output; the XML itself is served at `/d/<dossier>/doc/<number>.xml`.
- Column layout moves from inline styles to CSS classes, because the site's content security policy forbids inline styles.
- Expectation `[[expect.reference]]`.

## Capabilities

### New Capabilities

- `document-xml`: the XML form, its schema, references, XSLT rendering and download.

### Modified Capabilities

- `document-text`: the document text page is produced by XSLT from the XML and resolvable references are links.

## Impact

`legislation/` (`xmldoc.py`, schema, stylesheet, model, migration, import hook), `reader/` (document page, XML route, stylesheet), manifest of 55K3719 (two reference expectations), tests.
