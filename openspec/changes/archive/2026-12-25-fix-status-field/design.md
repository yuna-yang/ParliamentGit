## Context

Counted on the local database (`var/dev.sqlite3`, 1,961 dossiers of legislature 56, every page stored) on 2026-12-25, by reading the header rows of every stored page:

- 1,751 pages print a status row, `<td class="td1x"> </td><td class="td0x"> STATUS </td>`; 1,750 of them follow it with `<td class="td1x"> Indieningsdatum</td><td class="td0x"> dd/mm/yyyy </td>` (56K0953 prints a status and no submission date).
- 208 pages print no status row and one row `<td class="td1x"> </td><td class="td0x"> dd/mm/yyyy </td>`: the markup and indentation of the submission-date row, with the label left empty. 184 of them are reports (`VERSLAG`); the rest are 8 lists, 4 budgets, 6 bills and 6 other documents.
- 2 pages print neither row.
- On all 208 pages the unlabelled date equals the `Indieningsdatum` printed for the main Chamber document further down the same page. On the 1,750 pages that print a labelled header `Indieningsdatum`, it also equals the main document's (1,750 of 1,750).

`sources/fiche.py` treats every header row with an empty label and no link as status lines, so the date landed in `status_labels` and `submitted_on` stayed empty. `status_labels` is not shown on any page; it is in the release JSON. No page of the site was fetched for this change (the brief forbids it); the French page and the Chamber's full record were therefore not compared.

## Goals / Non-Goals

**Goals:**
- A date can never be stored as a status; an unexpected status line stops the parse.
- The submission date of the 208 dossiers is stored where the model already has a place for it, and only when the page itself confirms it.
- A re-parse of stored pages that needs no request, is safe to run twice, and says what it changed.

**Non-Goals:**
- No new model field and no migration. The only change to a page is one line of the dossier overview (decision 5).
- No mapping of status labels to outcomes (work item 19).
- Re-reading stored plenary reports or PDFs after their parsers change (still a known gap in `README.md`).

## Decisions

1. **A status line is a line with at least one letter and no digit.** Every status seen (11 distinct lines) is capital letters and spaces. Refusing digits makes "a date as a status" impossible by construction and stops on anything new; a narrower rule (a fixed list of labels) would make every new label of the Chamber an unreadable page. Alternative considered: silently skip a date line. Rejected: it would drop something printed.
2. **The unlabelled date is the submission date only when confirmed on the same page.** The row has the markup of the submission-date row, but a position is not a statement. The page does state the filing date of the dossier's own main document with a label, and on every page that prints both, the two are equal. So the parser stores the unlabelled date as `submitted_on` when (a) no labelled `Indieningsdatum` is in the header, (b) it is the only unlabelled date, and (c) it equals `filed_on` of the first main document whose body is the dossier's chamber. Otherwise `FicheParseError`. Alternatives considered: store it unconditionally (an inference from layout); keep it under an invented key in `extra` (the 208 dossiers would stay without a submission date although the page prints it); fail on every such page (208 unreadable pages). The check runs after the document rows are read, since the header comes first.
3. **Re-parse = a page import whose bytes come from the archive.** `import_case` is split: acquiring and parsing stay in it, the transaction that writes (`ImportRun`, handlers' `apply`, post-apply hooks, stale review items) becomes `write_parsed(manifest, parsed, result, origin, before_write)`. The re-parse step loads the latest snapshot with `archive.load` (digest verified), parses it with the registered dossier-page handler, compares with the stored records, and calls `write_parsed` only when something differs. This reuses the write path that `import_legislature` already runs when it refreshes an unchanged page, including the rebuild of XML and detected versions for dossiers with stored texts. Alternative considered: update only the fields that differ. Rejected: a second write path, and derived records would not follow a change in the document list.
4. **Comparison decides, not a version number.** A dossier is written only when a header field, the documents with their authors, or the calendar lines differ from the stored ones. That makes the second run a no-op without tracking which parser version produced a row, and the per-field counts fall out of the comparison. Fields reported: `title`, the five dates, `gazette_number`, `status_labels`, `extra`, `documents`, `stage_events`.
5. **Run origin `reparse`.** `ImportRun.origin` has no fixed choices and holds 10 characters. `import_legislature` so far took the dossier's `last_run` when it was `live` as the last reading; with a re-parse run in that place an earlier reading would be forgotten, so the refresh period now asks for the latest run of origin `live` of that dossier code. The dossier page's "Last read on" line would then read as if the site had been read that day, so for a run of origin `reparse` the page says "Stored copy read again on" that date, beside the unchanged retrieval date of the copy.
6. **Concurrency and failure.** Inside the transaction the dossier row is locked, the editor rule is checked again, and the dossier must still point at the snapshot and run that were compared; otherwise nothing is written and the dossier is reported as "imported meanwhile, run again". An unreadable page, a missing or altered archive file and a refused write are listed and the command exits non-zero at the end; a lost database connection stops the run. Output goes to `var/bulk/<legislature>K-reparse-<time>.jsonl`, one line per dossier examined with its outcome (a run that changes nothing still writes one "unchanged" line per dossier), and for a changed dossier the values before and after of every field that changed, documents and calendar lines included. (Sentence corrected on 2026-12-25 after review: it said "one line per dossier that changed or failed" and named the header fields only, which was not what the code does.)
7. **Place.** The step lives in `sources/bulk.py` beside `import_legislature` (same skip rule, same logger), the command in `sources/management/commands/reparse_pages.py`. Options: `legislature`, `--from`, `--to`, `--dry-run`.

## Risks / Trade-offs

- The unlabelled date may mean something else on a page not seen yet → the confirmation against the main document's labelled date; a page that does not confirm becomes unreadable and is listed, not guessed.
- A future status label containing a digit makes its page unreadable → loud by design; the stored copy is the evidence to extend the rule with.
- A changed dossier with stored texts has its XML and detected versions rebuilt inside its transaction → the same cost as a page refresh; only changed dossiers pay it.
- Another process may write the same SQLite file while the command runs (the text step was running during development) → transactions are per dossier and short; SQLite transactions start immediately and wait for the lock; a lost connection stops the run, which can simply be started again.
- A dossier that the re-parse leaves unchanged keeps its old run, so its recorded parser version stays the one that produced the rows. That is accurate: those rows were produced by that version and are confirmed equal by the new one.

## After review (2026-12-25, same pull request)

An independent review of the built change raised five points; the main specs were edited directly, since this change was already archived. What differs from the decisions above:

- Decision 2: the page still does not print the label, so a submission date read this way is stored with a mark in `extra` (key `submission date printed without a label`, value the date as printed). The overview, the timeline and the dossier's JSON say it. No model field was added.
- Rows without a label outside the header were skipped in silence, against "nothing printed is dropped". The row that closes a stage keeps its remark in `extra` under `<stage number>. <stage name> / (no label)`. An unlabelled row in a document block becomes a note of that document, as unlabelled rows of a sub-document already did; a date there is not a filing date, because, unlike the header date, no labelled row of the page confirms it. Parser version `fiche-nl-0.6`.
- Decision 5: the overview of a re-parsed dossier also gives the date of the latest run of origin `live`, so the last reading of the site stays visible when the page did not change and kept its first snapshot.
- Decision 6: the sentence about the log is corrected above. The delta in `specs/legislature-import/spec.md` of this archive still says "one line per changed dossier"; the main spec is the current wording.
- The command ends with an error, and names no log, when no stored dossier falls in the requested legislature and numbers.
