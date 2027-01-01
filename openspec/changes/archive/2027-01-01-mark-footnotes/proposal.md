# Mark the footnotes of a document

## Why
A note at the foot of a column was stored as a paragraph of the text. The stored blocks keep neither type size nor drawn
lines, so nothing that reads them can tell a note from a paragraph: notes count as changed paragraphs, and 85 stand in the
running text of amendments.

## What Changes
- A block under the short line above the notes of a column gets the role `footnote`.
- Its text, place, anchor and language stay, and every reader of the text still takes it as text.
- The XML of a document names its footnotes, and the page prints them smaller.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`), the role in `legislation/models.py` with migration 0017, the XML
(`document-4`), and each query for the text of a document. On the branch `pdf-series-2`.
