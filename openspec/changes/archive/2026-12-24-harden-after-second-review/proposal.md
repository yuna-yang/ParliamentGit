## Why

An independent review of work items 5 to 10 reproduced twelve defects. Three could make the application state something false: a re-import of one dossier silently removed another dossier's votes; the comparison treated "10-12" and "1012" as equal; and blocks whose language could not be determined were left out of every comparison.

## What Changes

- A republished plenary report still replaces what was read from the old copy, but every other dossier that loses records gets an open review item, and its votes page says what happened instead of "nothing imported".
- Comparison keys ignore a hyphen only between two letters or after a letter at the end of a token; hyphens between digits or standing alone are compared. Text is normalised to one Unicode form and soft hyphens are dropped before comparing.
- Blocks of undetermined language are part of every language's version text.
- An HTMX request for an unknown version or language gets the explanation with status 200 (HTMX does not display 404 bodies) and the refreshed language list.
- Timeline, votes page and export order plenary entries by date, sitting number and paragraph.
- A vote whose printed question stands more than 8 paragraphs before it opens a review item.
- When both compared versions are pointers, both documents' statements are cited.
- The plenary page shows only this dossier's agenda items and the annexes of its votes.
- A version whose anchors are missing gives an explanation, not an error page.
- "Not modified" answers for a release carry the ETag, caching and CORS headers, and understand lists, weak tags and `*`.
- The release page links only to official hosts and shows a fallback when a stored layout cannot be displayed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plenary-votes`, `text-compare`, `timeline`, `releases-api`.

## Impact

`proceedings/handlers.py`, `sources/review.py`, `legislation/diffing.py`, `legislation/models.py`, `reader/views.py` and templates, `releases/views.py` and templates, `releases/export.py`, eight new tests.
