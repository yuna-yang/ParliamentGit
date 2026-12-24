## Why

Of the 1,961 dossiers of legislature 56 read from their page, 380 list an adopted text next to the original bill. Their text is on the Chamber's site as PDF and the reader can already show a document's text, but only the two dossiers with a case file have any. Showing how a bill changed starts with having the text of its versions.

## What Changes

- `manage.py import_texts <legislature>`: for each dossier read in bulk that lists at least one adopted text, fetches the PDF of the main document and of each adopted text through the existing fetcher (one request per pause the site asks for), extracts the text with the existing extractor and stores it with its XML, one document at a time. Resumable; a PDF already in the archive is read from there and not requested again; stops by itself when the site is in trouble.
- A dossier that holds texts from this command stays a bulk dossier: its page is still refreshed by `import_legislature`. Only records from a case file protect a dossier.
- Bulk reading opens no review items: nobody is assigned to them. A reference that cannot be opened stays listed on the document's page, and the text step's log counts them per document.
- An import from a case file removes texts the file does not name, so an editor taking over a bulk dossier gets the same records as on an empty database.
- The extractor removes control characters (extractor version 0.2); PostgreSQL refuses NUL in text.
- On SQLite, transactions take the write lock at their start, so two import commands at once wait for each other.
- The fetcher tells "larger than the limit" apart from other failures.

No text versions and no comparison yet: which part of a document is the bill's text is the next work item.

## Capabilities

### New Capabilities

- `bulk-document-text`: text of the version documents of dossiers read in bulk.

### Modified Capabilities

- `legislature-import`: what protects a dossier from the page import; no review items.
- `source-ingestion`: which sources may be imported; where the extractor version is recorded; oversize responses are a distinct refusal.
- `document-xml`, `editorial-review`: review items only for case-file imports.
- `document-text`: unusable PDFs in the bulk step; control characters; a case file is the whole list of texts.
- `runtime-environment`: SQLite transaction mode.

## Impact

`legislation/bulktexts.py` and its command (new), `legislation/handlers.py` (storing a text and rebuilding XML become functions shared with case imports), `sources/bulk.py` (protection rule, manifest marked as bulk), `sources/review.py`, `sources/manifest.py`, `sources/fetch.py`, `legislation/pdftext.py`, `parliamentgit/dburl.py`, tests, README, deployment notes, development plan.
