# Keep the two languages of a page apart

## Why
On amendment sheets a Dutch and a French heading set a few points apart were stored as one block ("VERANTWOORDING /
JUSTIFICATION", 56K0674004 p. 3), and so were the lines under them. "A." over each half was taken for a list mark (56K0785003
p. 4), the same table of figures in both halves became one table (56K1405009 p. 6), and a justified sentence printed under
four rates was cut into five columns (56K1378029 p. 31), so that its amendment could not be read.

## What Changes
- The gutter between the two languages of a page holds also where no single line has words on both sides of it.
- It is never taken for the space after a list mark.
- The same figures on both sides of a drawn rule between the languages are two tables.
- Equal stretched lines count once as evidence for a column; equal rows of a form still count each.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`), on the branch `pdf-series-2`.
