# Read columns and cells apart that were stored as one line

## Why
The reader looked for the gutters of a page and applied one only where a line of the band showed it clearly. A table row alone
among prose (56K0484001 p. 15), a label as long as its column is wide, a lone cell beside an article (56K1182001 p. 169) or the
rows of a table between two columns of text (56K0855001 p. 12) were stored joined: two cells in one line.

## What Changes
- A drawn rule parts the words of a line wherever it is seen in print: also as one part of a path that draws a whole grid, and
  where the ground of a cell covers half of it. A rule under an opaque sheet or in the colour of the paper parts nothing.
- The rows of a band that drawn rules part where no gutter does are a band of their own.
- A gutter that many lines of the page show holds in a short paragraph too, and may be crossed by a long label.
- The last lines of a text in two columns go on in the columns of the page before.
- One short cell beside a column of justified lines is a column.
- A list mark that stands apart goes with the text in the next column, unless a drawn rule parts them.

## Impact
`legislation/pdftext.py`, `legislation/pdfpaint.py`; `pdftext-0.10`, on the branch `pdf-series-2`. All stored PDF texts are out of
date once, as for the other items of that branch.
