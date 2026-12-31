# Leave out type too small to read

## Why
Three PDFs hold single letters or digits in type far below a point (56K1244001 p. 106, 56K0597001 p. 37, 56K0963029 p. 218):
marks nobody can read. Each way kept some of them, so they disagreed on 13 letters.

## What Changes
- Both ways leave out a letter whose type is smaller than 1 point and whose box is smaller than 2 points both ways.
- The size of the type decides, never the height of the ink alone: a full stop and a dash are as small.

## Impact
`legislation/pdftext.py`, `crosscheck/pdfwords.py`; `pdftext-0.10`, `pdfium-text-0.3`, on the branch `pdf-series-2`.
