## Why

The reader took a line for the heading of an amendment only as "Nr. N van" or "N° N de", and read the language of a
column from that line. Sheets print "Nr. 1 mevrouw Verkeyn c.s.", "Nr. 6. van de heer Ravyts c.s.", "N° 10 De Mme Merckx"
and, on eight sheets, a heading in the other column's language. Such an amendment was refused, and so was the one before
it, whose text seemed to go on. A citation at the start of a line ("nr. 6 van mevrouw Van den Bosch, dat ...") made the
amendment it stands in not read.

## What Changes

- A heading is a capital N, a number and who tables the amendment, with or without a preposition. In lower case it is a
  citation.
- **Changed definition:** the language of a column comes from its running text, counted over the sheet; the heading tells
  it only when the text does not.
- Two headings side by side with different numbers have a reason of their own; the amendment whose number the misprint
  repeats is still read from its own two headings.
- "(retrait)" is a withdrawal marker.
- A page in Dutch, French and German is read without its German column, and the sheet gets a note.
- Reader version amendments-0.5: every sheet is read again.

A heading printed in the other language is not noted on the sheet: it is stored and shown as printed, and nothing is
left unread because of it.

## Capabilities

### Modified Capabilities
- `amendments`: which lines are headings, and how the language of a column is told.

## Impact

`legislation/amendments.py`; tests; README, development plan, API example. The stored sheets are read again by
`import_amendments`, without a request to the Chamber's site, then `match_names`. No migration.
