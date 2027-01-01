# The start page opens with the comparison

## Why
The comparison of a bill's versions is what this site adds to the other sites about the Chamber. The start page opened with a list of dossiers, so a first visitor did not see it.

## What Changes
- The start page opens with the heading “See how a Belgian bill changed”, one sentence of explanation, three example bills that open on their comparison, and links to the bills that changed most and to all bills with a comparison. The list of dossiers follows under its own heading, unchanged.
- A filtered list and the later pages of the list keep the heading “Dossiers” and have no opening.
- An example is shown only when its dossier is stored with a comparison.
- The smoke test looks for the new heading.

## Impact
- Specs: dossier-reader
- Code: `reader/views.py`, `reader/templates/reader/index.html`, `reader/static/reader/site.css`, `docs/deploy/smoke-test.sh`
- No migration, no change of stored data, no change of a reader or check version.
