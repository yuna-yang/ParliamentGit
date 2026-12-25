# Proposal

## Why

The site can compare two versions of a bill word by word, one dossier at a time. Nothing yet says, for a dossier or for the legislature, how much of the text changed in the Chamber, nor where the dossiers of a legislature stand. Both answers are in the stored records; they need counting, a place to be shown, and an honest statement of how much of the legislature they cover and that no editor has checked the versions software found.

## What Changes

- Per dossier with at least two versions of its text: a block on the overview and on the comparison page giving, for Dutch and for French, how many paragraphs of the earliest version are unchanged, reworded or removed in the latest version and how many were added, each count a link to the existing comparison of those two versions, with the limits of the comparison beside the numbers. A latest version that only states "same text as document N" is shown as a true zero.
- The counts are stored in a small table by `manage.py build_change_summary <legislature>` (no request, one dossier per transaction, safe to repeat); a stored count is used only when it belongs to the dossier's current versions and the current comparison code, and the page says when none is stored.
- One overview page per legislature, `/overview/<legislature>/`, linked from the start page: coverage figures computed from the database; a table of all compared dossiers (type of main document as printed, committee, number of amendment documents listed, the four counts) filtered by type, sorted on request by the number of changed paragraphs, fifty to a page; and "where bills stop": dossiers by the status the Chamber prints, split by type of main document, with counts of the milestone dates present and the median number of days from submission to the Chamber vote.
- The start page takes three more filters (printed status, type of main document, milestone dates present) so that every count of "where bills stop" opens the list of dossiers behind it.
- `manage.py coverage <legislature>` prints the same coverage figures as the page.
- `manage.py sample_comparisons <legislature> --out <file>` draws a reproducible sample of 30 software-found comparisons, spread over the types of bill, and writes a checklist for a person to fill in.
- The dossier's JSON gains the stored counts.
- Wording: "text changed in the Chamber", never who changed it. No percentage, score or ranking.
- Found while reading sampled comparisons, and part of this change: the comparison joins the heading of a renumbered or new article ("Art. 4 (vroeger art. 3)", "Art. 3 (nieuw)") to its paragraph instead of reporting it as an added paragraph (comparison engine diff-0.2), and the counts say how many reworded paragraphs differ only in their article number.

## Capabilities

### New Capabilities

- `change-overview`: counts of changed paragraphs per dossier, their storage, and the overview of a legislature (coverage, compared dossiers, where bills stop), with the commands that fill and report them.

### Modified Capabilities

- `dossier-reader`: the start page filters by printed status, type of main document and milestone dates, and links to the overview of each legislature.
- `releases-api`: the dossier's JSON carries the stored change counts.
- `text-compare`: an article heading that carries the note of its former number, or that it is new, is joined to its paragraph before alignment.

## Impact

`legislation/models.py` and a migration (one new table), `legislation/bulktexts.py` (one query helper), `legislation/diffing.py` (heading rule, engine version), new `reader/changes.py` and `reader/overview.py`, three management commands under `reader/management/commands/`, `reader/views.py` (start-page filters, the block on two pages), `reader/urls.py`, templates and CSS, `releases/export.py`, tests, README, deployment notes, development plan. No new dependency, no request to any site.
