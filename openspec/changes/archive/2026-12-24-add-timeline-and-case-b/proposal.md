## Why

A reader wants the course of a bill in one dated list. And one case proves little: the pipeline has to carry a second, differently shaped dossier without new code paths for it.

## What Changes

- Timeline page `/d/<dossier>/timeline/`: milestones, documents and procedure calendar from the dossier page, and votes and statements from the plenary reports, in date order, each entry naming the record it comes from. Entries are never merged.
- Second case, dossier 55K3469 (government bill on jammers, amended in committee): manifest with seven sources, one editor link, three text versions and nine expectations. Its files were fetched from the official site by the application's own fetcher.
- What the second case required, as general changes:
  - references to a whole document, "(DOC 55 3469/004)", are recognised, linked, and accepted as evidence for a pointer version;
  - before comparison, an article number printed on its own line is joined to the paragraph after it, and a paragraph cut by a page or column break is joined to its continuation.

## Capabilities

### New Capabilities

- `timeline`: the dated list of a dossier.

### Modified Capabilities

- `document-xml`: references to a whole document.
- `text-compare`: paragraph normalisation before comparison; whole-document references as pointer evidence.

## Impact

`reader/` (timeline view, template, tab, CSS), `legislation/` (`xmldoc.py`, schema, stylesheet, `diffing.py`, stage hook, reference expectation), `manifests/55K3469.toml`, tests.
