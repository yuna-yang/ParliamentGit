## Why

Of the 5,964 amendments on the sheets of legislature 56, 127 are not read. In about a hundred of them the wording of the amendment itself is printed without a fault. What stops the reader stands beside it: a ministry's name in capitals inside an instruction, a proposal annexed to the amendment, a table in the justification, a letter or an opinion behind the names, or two short columns that the text layer gives as one paragraph.

## What Changes

- A line in capitals is a heading only when it opens its paragraph or stands under capitals. Capitals that go on with a sentence belong to it, and capitals in quotation marks are wording.
- More forms of the justification heading (".JUSTIFICATION", "REMARQUE", the Dutch heading over French text).
- A proposal annexed to an amendment ("Bijlage bij amendement nr. 2") gets a role of its own, `annex`.
- A paragraph that holds the lines of both columns in turn is divided when the two halves are the same words, or when their words prove the languages.
- A table, or text across both columns, in the justification is left out, and what begins on a later page behind the names is left out. The amendment is read and carries a note that says what was not read. In the instruction or the wording a table still makes the amendment not read.
- Annexes to all amendments of a sheet end the reading, with a note on the sheet.
- The reader version becomes `amendments-0.7`; every sheet is read again.

## Impact

- `legislation/amendments.py`, its tests, README, development plan, API document.
- `legislation/models.py` (role `annex`, a migration of choices only), the amendments page, the dataset (`annex_nl`, `annex_fr`).
- Sheets with such a note count as read in part.
