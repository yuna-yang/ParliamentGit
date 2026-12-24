## Why

The comparison marks what changed but stops there: a reader who sees a changed word cannot ask the site how it changed. The owner asked for exactly that (2026-12-24): select a modified word and see how it was changed. The records needed to answer are already stored (text versions, amendments with their proposed text, plenary decisions); they are only not connected at the level of one change.

## What Changes

- Every change in a comparison (a removed run, an added run, or a replacement as one unit) is a link. Selecting it shows, beside the comparison, the wording before and after, where both are printed, which tabled amendment proposes the added wording, what the plenary decided on that amendment, and the same paragraph in every version of the text.
- Each change has its own address, so it works without scripts and can be cited.
- Matching a change to an amendment is a text comparison (new module `legislation/matching.py`), shown with its limits: it shows where wording was proposed, never that the proposal was adopted.

## Capabilities

### New Capabilities

- `change-detail`: what the site shows about one change of a comparison.

### Modified Capabilities

None. The comparison result keeps its content; changes inside it become links.

## Impact

`legislation/diffing.py` (rows keep both paragraphs and group segments into changes), `legislation/matching.py` (new), `reader/views.py`, `reader/urls.py`, three templates, CSS, one small script, tests. No schema change, no new dependency.
