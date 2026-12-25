## Why

The site shows that a bill's text changed between two documents, and for the dossiers read in bulk it cannot show what was proposed in between: the amendment sheets are listed and never read. On 2026-12-25 the local database held 807 amendment sheets in 402 dossiers of legislature 56, and amendments were stored for three sheets only, all of case-file dossiers of legislature 55. The reader that reads those three (amendments-0.1) was written against two sheets; on a trial of 20 sheets of legislature 56 it placed targets, bracket lines and government headings wrongly without saying so.

## What Changes

- New command `manage.py import_amendments <legislature>`: for every amendment sheet the dossier pages list, obtain the PDF through the bounded fetcher (as `import_texts` does: archive first, size limit, one request per 5 seconds, one document per transaction, resumable, `--limit`, `--dry-run`, a JSONL log), store the copy and the text blocks, and read the amendments. It ends with an error when a request failed, a file could not be read, or anything on a sheet was not read. Case-file dossiers are skipped.
- The amendment reader is rebuilt from the 20 trial sheets (`amendments-0.2`): a state machine per language column over the printed markers (heading, lines in brackets under it, target, instruction, wording in quotation marks, justification heading, signatures, footnotes). The language comes from the heading, not from a guess per block.
- **What the reader cannot place is not guessed.** An amendment with a part it cannot place (no target line, a table, text across both columns, an unknown heading in capitals, quotation marks that do not pair, a duplicate number, one language missing, a gap in the numbering after it) is stored as *not read* with the reason and with nothing of its text; a sheet without any amendment heading is stored as refused. Both are shown on the dossier's amendments page with a link to the official PDF, and counted.
- Amendments carry who read them: `origin` "software" (read in bulk, checked by no editor) or "editor" (read for a case file, where an editor follows up), and the reader version. A sheet's reading is one row (`SheetReading`) with its notes. Sheets read in bulk open no review items.
- The amendments page works for bulk dossiers: number, heading and signatures as printed, the lines printed under the heading (sub-amendment, withdrawal), target, instruction, proposed wording and justification in both languages with their anchors, the official PDF, the software warning, and the list of what was not read.
- The comparison shows, under a changed or added paragraph, a collapsed line "Amendment no. N in document M proposed wording that matches this change" by the text-match rule of the change inspector, which now also covers amendments read by software. Every such line says it is a match made by software on wording, not that the amendment was adopted or caused the change.
- The overview's coverage figures gain: sheets listed, sheets read, amendments read, amendments not read, dossiers with both a comparison and an amendment read.
- Data: `/downloads/amendments.csv` and `/api/v1/dossiers/<code>/amendments/` (paged), both with the origin; the dossier's JSON answer gains `origin`, `not_read`, `sub_amendment_of` and `signed_printed` per amendment.
- The scheduled refresh obtains and reads the amendment sheets of a dossier whose page it wrote, after the versions of its text, within the same budget of requests.

Not in this change: the outcome of an amendment (votes in committee and plenary: work item 25; only the withdrawal marker a sheet prints is stored), identifying signatories as persons (work item 26), feeds, a change event of its own for "amendment read" (the event for the sheet's stored text is recorded), search.

## Capabilities

### New Capabilities

- `bulk-amendments`: the command, what it asks the site for, how a sheet is read and refused, and the record of who read it.

### Modified Capabilities

- `amendments`: the record keeps the lines printed under a heading, footnotes and signatures; an amendment can be stored as not read; the page says who read the amendments and lists what was not read; a review item is opened for case-file sheets only.
- `change-detail`: the match covers amendments read by software, leaves out those not read, and says who read the amendment.
- `text-compare`: a changed paragraph names the amendments that propose its wording.
- `change-overview`: the coverage figures include the amendment sheets.
- `data-downloads`: a file of amendments.
- `releases-api`: a paged list of a dossier's amendments; each amendment says who read it.
- `scheduled-refresh`: amendment sheets of a written dossier are obtained and read.

## Impact

- Code: `legislation/amendments.py` (rewritten), `legislation/bulkamendments.py` and its command (new), `legislation/handlers.py`, `legislation/models.py` with migration 0007, `legislation/matching.py`, `legislation/bulktexts.py` (one hook), `reader/views.py`, `reader/changes.py`, four templates, `releases/export.py`, `releases/lists.py`, `releases/datasets.py`, `releases/urls.py`, `sources/refresh.py`.
- Data: two new columns and one new table; existing amendments keep origin "editor". No fetched data is changed. The full fetch is about 784 requests (65 minutes of waiting at one request per 5 seconds, about 91 minutes with reading) and is run by the owner after merge.
- A release of a case-file dossier made after this change differs from its predecessor in the four new fields of each amendment and, when the sheet is read again, in the lines under a heading being parts of their own.
