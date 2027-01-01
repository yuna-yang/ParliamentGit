# Read rows and words by their own type

## Why
On 64 of 1,509 pages lines were stored letter by letter ("R a m i n g v a n", 56K1736001 p. 23). Letters were put in one
row when they stood within a fixed 3 points of each other, each measured from the last: in tables set in 4 to 6 point type
rows lie closer than that, so letters of several rows were sorted into one. Words ended at a fixed 2 points of white or at any
printed space, which cuts letter-spaced type and joins words set tight.

## What Changes
- A letter belongs to the row whose top or foot it shares, within a share of the height of its type.
- A word ends where the white is wider than that between the letters around it.
- Words of one size on two baselines do not mix in one phrase of a line.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`), on the branch `pdf-series-2`.
