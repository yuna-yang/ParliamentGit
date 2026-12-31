# Place letters by their baseline when a font declares a false depth

## Why
The PDF library puts the box of a letter as far below its baseline as the font's `Descent` says. Cambria declares 2.46
type heights, so the box lies two lines under the letter. Where each line is clipped to its own area the letters were taken
for hidden and left out: 1,379 letters on 4 pages of 56K1766001 and 56K1382001. Elsewhere such letters broke words and lines.

## What Changes
- A font that declares more than half a type height below the baseline is given a quarter of one, for its boxes.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`, on the integration branch `pdf-series-2`). Stored texts are read again once, after the last item of the series.
