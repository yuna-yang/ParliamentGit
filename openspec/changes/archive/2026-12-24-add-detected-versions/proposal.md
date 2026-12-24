## Why

The comparison of versions, the point of the site, exists for two dossiers because only an editor's case file can say which blocks of a document are the bill's text. The Chamber prints the same headings and closing lines in every document of a kind, so software can locate the text in most documents, provided it refuses when the marks are missing and says that no person checked the result.

## What Changes

- A finder locates the bill's own text in the main document (members' bill, government bill, proposed resolution) and in adopted texts, from the printed heading, the first article or the address to the Chamber, and the closing line; it reads a document's own statement that its text is the same as another document's. It refuses, with a reason, when a mark is missing, the kind of document is not handled, or the text is mostly tables.
- What it finds is stored as a version with origin "detected" and the finder's version. Versions declared by an editor keep origin "editor" and are never replaced by detected ones; a case import replaces detected ones.
- Detected versions are rebuilt whenever a text of the dossier is stored by the bulk text step and whenever the dossier's page is refreshed in bulk; `manage.py find_versions <legislature>` rebuilds them from the stored texts without a request.
- The comparison page and the detail of a change say when the versions were found by software and not checked; the JSON gives each version's origin. The start page marks a dossier as compared only when it has at least two versions.
- A detected version does not make a dossier an editor's.

## Capabilities

### New Capabilities

- `detected-versions`: locating versions of a bill's text without an editor.

### Modified Capabilities

- `text-compare`: versions may be declared or detected; the page says which.
- `change-detail`: the detail of a change says when software located the versions.
- `releases-api`: each text version in the JSON states its origin.
- `legislature-import`: detected versions do not protect a dossier and survive a page refresh.
- `dossier-reader`: what "text compared" means on the start page.

## Impact

`legislation/stagefinder.py` and the `find_versions` command (new), `legislation/models.py` and a migration (two fields on the version record), `legislation/handlers.py`, `legislation/bulktexts.py`, `sources/bulk.py`, comparison and change-detail templates, start page, `releases/export.py`, tests, README, deployment notes, development plan.
