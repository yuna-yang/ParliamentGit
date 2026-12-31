## Why

The wording two documents share ends where one of them was amended. The check of where a text starts and ends took that place
for the text's own edge, so every text whose first or last article was amended was a disagreement, with the stored version
right. A main document was also compared with the first adopted text only, which may hold one part of the articles.

## What Changes

- Where the shared wording ends in words the other document does not hold, it answers with a range: from its last shared
  sentence to the next edge printed around a text. At the start the range covers the first run of shared wording in the same
  part, and what the other document does not hold above it, up to the next printed edge.
- A range contradicts a paragraph outside it. It confirms none inside it: the shared wording is then not counted among the
  methods that agree, on the page of the check and on the dossier page.
- When no other method gives paragraphs, the row is not comparable (`amended-edge`).
- A main document is compared with every adopted text that prints a text of its own.
- "(nieuw opschrift)", "(nouvel intitulé)" is an edge: the amended title above it is not the text.
- Versions alignment-0.3 and bounds-rules-0.2. The tolerances do not change.

## Capabilities

### Modified Capabilities
- `extraction-cross-check`: what the shared wording says at an amended edge, and what it is compared with.

## Impact

`crosscheck/bounds.py`, `crosscheck/rules/bounds.py`, `crosscheck/about.py`, `reader/checks.py` (the line of a dossier page);
tests; README, API, development plan, deployment notes. Rows are computed again by `cross_check`. No migration, no request.
