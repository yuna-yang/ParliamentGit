# Read the single letters the check missed

## Why
On a few pages the stored text is right and the second reader (PDFium) lacks or repeats single letters: a sign whose glyph
has no shape is not in PDFium's text ("CO₂", "145²⁶"); a narrow letter drawn twice for weight is read twice (the Roman numerals of
56K1223001); a letter that two crossing texts share is taken for a repeat and read once (56K1606001).

## What Changes
- A sign without a shape is read from the text the file declares for it. Where none is declared, only its place is known: a
  stored letter answers for it when the letters on both sides are the same.
- A letter is a repeat when it lies nearer to the first one than a tenth of its type size, and a letter beside it repeats too.

## Impact
`crosscheck/pdfwords.py`; `pdfium-text-0.3`, on the branch `pdf-series-2`. The stored text does not change: its own rule for
repeats also asks for the same font and size, and no page was found on which it leaves out a letter that is printed.
