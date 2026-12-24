## Why

With a whole legislature stored, a reader wants to go from a bill to the people printed on it and back: what did this member submit, amend, report on.

## What Changes

- `/members/`: the members printed as author of at least one stored document, with a name filter.
- `/m/<key>/`: one member: name and party as printed, and the documents the member is printed on, by kind (bills and proposals, amendment documents, reports, other), newest first, fifty to a page.
- Author names on a bill's page link to the member's page; a search on the start page also names the members whose name matches.
- The page parser takes a member key only when it is 1-20 letters, digits or underscores.

## Capabilities

### New Capabilities

- `member-pages`

### Modified Capabilities

- `dossier-reader`: links to members.
- `source-ingestion`: form of a member key.

## Impact

`reader/members.py` and two templates (new), routes, header navigation, start page and bill page templates, an index on the member key (migration), parser 0.4, tests.
