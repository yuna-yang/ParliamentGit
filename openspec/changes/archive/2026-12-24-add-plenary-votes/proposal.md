## Why

The point of the project is to separate tabling a text from voting on it. Case A needs this: the member who tabled amendment 2 voted against it, and the member who tabled amendment 1 withdrew it. The plenary report holds the evidence, in a Word-export page with no machine-readable links.

## What Changes

- New source kind `plenary-report`. The parser reads the sitting date and number, the agenda items with the document references they cite, every vote marker in the body with its count block and the sentences printed before and after it, the annex with the names under each choice, and numbered speech headers.
- Stored for a dossier: the sitting; the paragraphs of the agenda items that cite the dossier and the annex of their votes (as quotable passages numbered by position); roll calls with one ballot per printed name; one decision per question (a roll call, the previous roll call applied again, or a statement by the chair); speech headers.
- Counts are cross-checked three ways (body, annex, number of names). An annex whose names do not add up stops the import; a body/annex difference is stored, shown and sent to review.
- The editor links decisions to amendments, or to the whole text, in the manifest (`[[decision_link]]`), and records a withdrawal with the quoted sentence (`[[statement]]`). A link that does not fit exactly one decision, or a quote not found exactly once, stops the import. Unlinked decisions are shown as printed and listed for review.
- A listed author and an annex name are the same person only when all name words are equal.
- Expectations `[[expect.vote]]`, `[[expect.ballot]]`, `[[expect.decision]]`; pages `/d/<dossier>/votes/` and `/d/<dossier>/plenary/<sitting>/`.

## Capabilities

### New Capabilities

- `plenary-votes`: reading plenary reports, storing roll calls, ballots and decisions, the editor's links, checks and pages.

### Modified Capabilities

None.

## Impact

`proceedings/` (report parser, models, migration, handlers, names), `sources/importer.py` (ordered post-import hooks), `reader/` (two pages, tab), manifest of 55K3719 (report, three links, seven expectations), tests with a report builder.
