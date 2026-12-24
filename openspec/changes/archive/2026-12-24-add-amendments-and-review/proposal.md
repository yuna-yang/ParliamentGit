## Why

An amendment sheet usually prints several amendments by different people. Votes are taken on single amendments, so each one must be a record of its own before any vote can be attached to it. And whenever the software cannot settle something, an editor needs a place to see it and decide.

## What Changes

- Each numbered amendment on a sheet becomes a record: number, sponsor as printed in both languages, withdrawal marker as printed, and its parts per language (provision targeted, amending instruction, proposed text, justification), each with the anchor of the block it was read from; signature lines as printed.
- A sponsor named in a heading is linked to an author listed for that sheet on the dossier page only when exactly one family name matches exactly.
- Review items: what the software could not settle (no target line, marker in one language only, unmatched sponsor, sheet without headings). An import never deletes them and never reopens an editor's decision; items no longer raised are marked as gone.
- Review desk under `/review/` (Django admin, login required): review items can be resolved or dismissed with a mandatory note; snapshots and imported records are read-only there.
- Manifest expectation `[[expect.amendment]]`; reader page `/d/<dossier>/amendments/`.

## Capabilities

### New Capabilities

- `amendments`: amendment records read from sheets, their check and their page.
- `editorial-review`: review items and the review desk.

### Modified Capabilities

None.

## Impact

`legislation/` (amendments parser, models, migration, handler hook), `sources/` (ReviewItem, review helpers, admin, importer hook), `reader/` (page, tabs), manifest of 55K3719, tests.
