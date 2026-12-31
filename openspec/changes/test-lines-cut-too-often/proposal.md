# Test lines that are cut too often, and stop counting printed rows as faults

## Why
The check only asked whether a stored line stands somewhere in PDFium's text. It could not see a line that the stored text
cuts in two where the page does not ("van | Richtlijn", 56K1833001 p. 79), nor words that are run together ("614strategie",
56K1278001 p. 100). And it counted a line as wrong when a program drew its words out of order (56K0717001 p. 7), although
the line is one on paper.

## What Changes
- A stored line that is not in PDFium's text also stands when it is one printed row: the words lie side by side on the page
  and no column begins between them.
- A stored line that is cut at a word space counts, where the space is no wider than the other word spaces of its row and no
  column begins there.
- A stored line whose words are parted otherwise than PDFium's counts, where its letters stand once on the page.
- A column of a page whose words are those of the other language than stored counts.
- Rows that agreed can disagree now: these are faults that nobody saw before, not new ones.

## Impact
`crosscheck/pdfrows.py` (new), `crosscheck/pdfwords.py`, `crosscheck/rules/text.py`; `pdfium-text-0.3`, `text-rules-0.4`, on the
branch `pdf-series-2`. The stored text does not change.
