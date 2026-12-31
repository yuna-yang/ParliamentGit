# Store no letter that cannot be known

## Why
Two PDFs name characters for their glyphs that are not the letters printed. The form of 56K1641001 gives a private code for
every letter, shown as boxes. On pages 96 to 102 of 56K1626001 a font's table belongs to other glyphs: the text stored was
"Accisnadxnsoinsn", and both ways read the same nonsense.

## What Changes
- A private-use character that none of the reader's tables of symbol fonts explains is a glyph without a letter: marked as not read, with the font's name.
- So is every letter of an embedded TrueType font whose table names a space for more glyphs that draw something than for glyphs that do not.
- The second reader (PDFium) finds such fonts by its own means: from the boxes of their spaces.

## Impact
`legislation/pdfglyphs.py`, `crosscheck/pdfwords.py`; `pdftext-0.10`, `pdfium-text-0.3`, on the branch `pdf-series-2`.
