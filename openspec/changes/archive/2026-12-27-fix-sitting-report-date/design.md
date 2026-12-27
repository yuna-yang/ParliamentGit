## Context

`bulkvotes._refusal` decides whether a file is the report of a listed sitting. Two of its conditions concern dates:
- the report must print a Dutch date line (`votereader.read_votes` gives `held_on`);
- that date must equal the list's date.

Sitting 78 of legislature 56 fails the second condition, although the report explains the difference itself: the
sitting of 27 November was resumed at 08.08 on 28 November and closed at 13.42 that day. The Chamber lists it on 28
November. The owner's rule is a general rule from the documents, never a patch for one sitting, and a mismatch of dates
that the report does not explain stays refused.

## Goals / Non-Goals

**Goals:**
- Take a report whose closing line prints the listed date, with both dates stored.
- Keep every other mismatch refused, with a reason that names what was found.
- Let the offline rebuild (`import_votes 56 --archive-only`) read s78 again with no request.

**Non-Goals:**
- Changing the vote reader or `READER_VERSION`.
- Changing the vote checks.
- Reading a suspension line ("geschorst op …") or the French closing line.

## Decisions

1. **What counts as the closing line.** A whole paragraph matching
   `^De vergadering wordt gesloten (op )?<weekday> <day> <month>( <year>)? om <hh>.<mm> uur\.?$`.
   - Anchoring on the whole paragraph keeps out "De vergadering wordt gesloten. Volgende vergadering vrijdag 28 november
     2025 om 13.45 uur." That line names the next sitting, and s78 prints it two lines before its real closing line.
   - It also keeps out a speech such as "ik sluit dus formeel de vergadering van 27 november".
   - Both forms, with and without "op", occur in the 158 stored reports.
   - The month names are those of `proceedings.report._MONTHS_NL`, the table the date line already uses.

2. **No year printed.** s78 prints "vrijdag 28 november" with no year. The rule compares what is printed with the
   listed date: weekday, day and month must be the listed date's, and a printed year must be the listed year. No year is
   filled in and no closing date is stored, so nothing is inferred. A sitting closes on the day it opened or later, so a
   list that gives an earlier day than the date line is refused whatever the closing line prints (added after a
   reading of the diff). The listed date is stored as `held_on`, as for
   every sitting read in bulk.

3. **More than one dated closing line.** All of them must print the same date. Otherwise the report contradicts itself
   and is refused. A malformed one (an unknown month, a day the month does not have) refuses the report with that
   reason, the same as a malformed date line.

4. **Where the code lives.** In `bulkvotes.py`, the module that owns the acceptance rule. It reads the paragraphs with
   `votereader.paragraphs` only when the dates differ (1 of 158 reports). So the vote reader, its output and its version
   stay as they are.

5. **What is stored.** A new nullable field, `Sitting.report_dated`, holds the date line of the report when it differs
   from `held_on`. It is empty otherwise.
   - Every sitting read so far was taken only when the two dates were equal, so the empty field is true for all stored
     rows and needs no backfill.
   - A case file's `held_on` is its date line, so its `report_dated` stays empty.
   - Considered instead: storing the report's date always. That would leave the stored rows empty until each is read
     again, so the meaning of "empty" would differ between rows.

6. **Reading s78 again offline.** `classify` sends a listing that this reader refused to the site ("request"). Under
   `--archive-only` that listing only waits.
   - The migration that adds the field also adds the suffix " (old date rule)" to `reader_version` on every listing
     whose stored refusal is the date mismatch ("the report is dated …"). The next run reads its stored copy
     ("archive") under the new rule.
   - The version is not emptied: an empty version with a stored sitting is how `case_file_sitting` recognises a case
     file's sitting, which would then never be touched (found by the test).
   - This is a one-off step for a changed rule, the same mechanism a new reader version uses. It removes no fetched
     data: the snapshot and the listing stay.
   - Considered instead: a version for the acceptance rule, stored on every listing. It would have the rebuild read all
     158 reports again to change one, and it would add a field for a rule that changes rarely. Not taken.

7. **What is shown and documented.** The sitting page shows the report's date beside the listed one, with the reason
   in words. The download and API column texts for `held_on` say that a report may print the earlier day at its top,
   when the list gives the day its closing line prints.

## Risks / Trade-offs

- [The Chamber might list a sitting under the day of a suspension line] → it stays refused. No such case is stored, and
  the rule follows the documents.
- [A closing line in another wording, such as "wordt opgeheven"] → refused, with the reason that no dated closing line
  prints the listed date. Such a report can be inspected and the rule widened in a later change.
