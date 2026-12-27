## Why

The cross-check fix plan (item VOT-5, pattern vote:P14) found one report of legislature 56 refused by the bulk vote step
for a reason that the report itself explains. Sitting 78 is listed by the Chamber on 2025-11-28 ("vrijdag AM"). Its
report prints "Donderdag 27 november 2025" at the top and "De vergadering van donderdag 27 november 2025 wordt hervat om
08.08 uur". It ends with "De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur". Both dates are true: the
sitting of 27 November was resumed and closed on the 28th, and the Chamber lists it under the day it was closed.
`bulkvotes._refusal` refuses every report whose date line differs from the list, so the file is stored as refused. As a
result, vote-numbers for s78 is "not comparable" (`reader-refused`), vote-totals for s78 is refused, and the run ends
with an error for as long as the refusal stays stored.

A survey of the 158 stored reports of legislature 56 (the paragraphs as the vote reader splits them):
- 18 print a date in their closing line, "De vergadering wordt gesloten [op] <weekday day month [year]> om hh.mm uur.":
  14 with "op" and 4 without. s78 is the only one without the year.
- The other 140 print "De vergadering wordt gesloten om hh.mm uur.", or "De vergadering wordt gesloten. Volgende
  vergadering <date> om …", which names the next sitting. Some print no closing line at all: they end on a suspension,
  "De vergadering wordt geschorst …".

Of the 18 reports with a dated closing line, 17 are listed under the date at their top (a sitting that closed after
midnight). Only s78 is listed under the date of its closing line.

## What Changes

- `proceedings/bulkvotes.py`: a report whose date line differs from the list's date is taken for the report of the
  sitting when its own closing line prints the listed date. The closing line is a whole paragraph of the form "De
  vergadering wordt gesloten [op] <weekday> <day> <month> [<year>] om hh.mm uur.". The weekday, day and month must be
  those of the listed date; a year, when printed, must be the listed year. Every other mismatch is still refused, with
  the closing date it found named in the reason:
  - a list date earlier than the report's date line;
  - a different closing date;
  - a weekday that is not the listed date's;
  - a different year;
  - the listed date printed only in "Volgende vergadering …" or in a speech;
  - no dated closing line;
  - two closing lines that print different dates.
- Model (migration 0005): `Sitting.report_dated`, the date printed at the top of the report when it is not the date of
  the sitting (`held_on`, the list's date for a sitting read in bulk). Empty otherwise, so the rows stored so far stay
  true. The help text of `held_on` says what it is for each origin.
- The same migration marks every listing refused for a date mismatch as read under the earlier rule (its
  `reader_version` gets the suffix " (old date rule)"). This lets `import_votes --archive-only` read the stored copy again under the new rule, with no request.
  `READER_VERSION` is unchanged: the vote reader is not touched.
- The sitting page shows both dates. The `held_on` column texts of the downloads and `docs/API.md` say that the report
  may print the earlier day at its top.

Not in this change: the vote reader, the vote checks (`crosscheck/`), the suspension line ("geschorst op …", s86), which
is not a closing line, and the French closing line, since the date line is read in Dutch.

## Capabilities

### Modified Capabilities

- `bulk-votes`: what makes a report the report of its sitting; both dates stored and shown.

## Impact

- Code: `proceedings/bulkvotes.py`, `proceedings/models.py`, `proceedings/migrations/0005_sitting_report_dated.py`,
  `reader/templates/reader/sitting.html`, `releases/datasets.py` (column texts only).
- Tests: `tests/test_bulkvotes_date.py` (new).
- Docs: README "Verified", `docs/API.md`, `docs/DEVELOPMENT-PLAN.md` 7.1.
- Data: after `migrate`, `import_votes 56 --archive-only` re-reads s78 from its stored copy (0 requests). It is stored
  with 0 votes, `held_on` 2025-11-28 and `report_dated` 2025-11-27.
