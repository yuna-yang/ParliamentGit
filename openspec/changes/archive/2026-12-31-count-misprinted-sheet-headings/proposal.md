## Why

The check of the amendment numbers disagrees on 35 of the 804 amendment sheets of legislature 56, and none of the 35 is
an error of the amendment reader. The check's own counter misses headings with signs without a width ("N° 86 de M. ..."
on 56K1342012), with "N°" over Dutch words or without a preposition, and counts references ("n° 10 du Service
juridique"). On nine sheets the sheet itself is misprinted: seven print a heading in one language in both columns, two
print different numbers over one amendment.

## What Changes

- The counter (`heading-count-0.3`) has its own rules for a heading: signs without a width left out, a capital N, a
  number, and somebody who tables an amendment, with or without "van" or "de". They are written apart from the
  amendment reader's.
- A heading in one language in both columns: the second counts for the other column, and the row names it.
- Columns that print different numbers: "the sources differ", with both headings, when the reader and the counter read
  the same two; otherwise a disagreement as before.
- Rules `sheets-rules-0.2`: every row of this check is computed once more.

## Capabilities

### Modified Capabilities
- `extraction-cross-check`: what the check of the amendment numbers counts as a heading, and what it says of a misprint.

## Impact

`crosscheck/sheets.py`, `crosscheck/rules/sheets.py`, the text of the check on the site, README and docs. No migration.
After deploying: `cross_check 56 --check amendment-numbers`.

Not done: the fix plan calls a sheet with one language in both columns "the sources differ" too. The two columns print
the same number there, so that verdict, which needs two different values, would be refused; the check asks which numbers
a sheet holds, and the three counts agree on it.
