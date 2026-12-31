# Tell what the sheet and the dossier page print apart from what a reader missed

## Why
The check of the signatories calls every difference a disagreement and leaves a sheet out when one printed name is nobody's. Most of these rows are neither: the sheet misspells a member ("Christophe D'Haese"), the page misprints an author ("Alexis, Rons"), or the page lists an author who signed no amendment. Both sources print what they print, and the row should show it.

## What Changes
- A second search, of all stored blocks of the sheet and of the stored dossier page, confirms each difference; the row is then "the sources differ" with both printed values.
- A printed name nobody has is shown beside the nearest name of the register and is joined to nobody.
- Only an amendment that could not be read leaves the signatures incomplete, not one that prints no name.
- A signature line with a bracket too few or too many counts, in this check, for the person whose full name opens it.
- The row of the amendment numbers shows both headings of a sheet that prints one in the wrong language.

## Impact
- Specs: extraction-cross-check
- Code: `crosscheck/signatories.py`, `crosscheck/rules/signatories.py`, `crosscheck/rules/sheets.py`, `crosscheck/about.py`
