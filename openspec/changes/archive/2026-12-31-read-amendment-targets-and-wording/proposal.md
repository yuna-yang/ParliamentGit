## Why

Of the 5,964 amendments on the sheets of legislature 56, 289 are not read. In about 160 of them the sheet names the provision in a form the reader does not know ("Punt 1", "Verzoeken 5 en 6", "A: Art. 2/1"), names it only in the instruction, or misprints a quotation mark. Quotation marks alone decide what is proposed wording, so a missing or turned mark also gave some thirty amendments the wrong division without a word.

## What Changes

- More forms of a target line are read, and a letter over the first part of an amendment.
- An instruction directly under the heading is read without a target line when it says what to do and does not point at a part of an article it does not name.
- The proposed wording is told from the instruction by both columns: a column whose marks fail takes the division of the other, only when that one is certain by itself and the paragraphs stand side by side. Otherwise the announcements ("luidende:"), the items of the lists and the closing marks decide, and only when both columns give the same.
- Such an amendment carries a note that names the misprinted mark and where the division came from; the amendments page, the JSON and `amendments.csv` show it.
- The later parts of an amendment ("B: Art. 5") get their own target, and notes at the foot of a page their own role.
- An amendment is not read when the columns divide it differently and nothing settles it, or when an instruction announces wording and none follows.
- The reader version becomes `amendments-0.6`; every sheet is read again.

## Impact

- `legislation/amendments.py`, its tests, README, development plan, API example.
- The stored parts of the amendments that are gained, and of some read before, change. No model field changes; the note is one of the notes of the sheet reading.
- `legislation/models.py`, `handlers.py`, `bulkamendments.py`, the amendments page, the exports (`reader_notes`).
- Not in this change: lines in capitals, lines across both columns, tables.
