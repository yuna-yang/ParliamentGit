## Why

On 19 amendment sheets of legislature 56 notes print their numbers in a column of their own, and 189 of those numbers are in
no amendment: the reader (`amendments-0.9`) joins numbers and notes only when there are as many of one as of the other, and
then in order, and drops the numbers without a word otherwise. On 56K0815002, page 8, the order also gave a wrong
pair: "3" stands before the end of note 2.

On paper the pair is shown by the place: the number stands level with the first line of its note. That holds for
every number on the sheets, within a hundredth of a line.

## What Changes

- The reader (`amendments-0.10`) puts each number before the line it stands level with, also inside a paragraph that holds
  several notes. When one number of a column stands level with no line, white between the notes has shifted the lines: every
  number of the column is then kept as a footnote of its own, beside notes without a number.

## Capabilities

### Modified Capabilities
- `amendments`: which note a number that stands apart belongs to.

## Impact

`legislation/amendments.py`, README and docs. The stored text blocks do not change. No migration. After deploying:
`import_amendments 56`, `match_names 56`, `cross_check 56 --check amendment-numbers --check sheet-signatories`.
