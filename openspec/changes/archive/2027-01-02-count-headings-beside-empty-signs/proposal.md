## Why

After the second reading of the PDF files changed (`pdfium-text-0.3`), the check of the amendment numbers disagrees on six
sheets of legislature 56 that agreed before: 56K0714003, 56K0914005, 56K0963005, 56K0963007, 56K1205005 and 56K1403004.
The reading now writes U+FFFC for a glyph that draws nothing and has no declared text, and seven headings hold one
("Nr. 12", U+FFFC, " van de regering"). The count does not know the sign and misses them. On paper the headings are complete.

## What Changes

- The heading count (`heading-count-0.4`) leaves that sign out, as it leaves out signs without a width.

## Capabilities

### Modified Capabilities
- `extraction-cross-check`: the signs a heading may hold.

## Impact

`crosscheck/sheets.py`, README and docs. No migration. After deploying: `cross_check 56 --check amendment-numbers`.
Not affected: should the sign stand for a digit that the font does not name, the count reads the shorter number and the row
disagrees, so nothing is hidden.
