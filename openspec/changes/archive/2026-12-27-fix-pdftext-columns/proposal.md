# Proposal

## Why

The cross-check of the text read from each PDF (pdf-text) compares the stored text with a second reading by PDFium.
Its diagnosis on legislature 56 (pattern pdf:T1) found that the column step of `legislation/pdftext.py` measures
gutters against a fixed width: a gutter was a strip of at least 8 pt (`GUTTER_MIN`), counted on whole-point bins, in
which word spaces narrower than 8 pt were bridged, and a band of one to three lines took every gap of 8 pt as a
gutter. So two justified columns 6 pt apart were read as one line ("Volksgezondheid en van de minister die de
Economische Volksgezondheid en van de minister die de Economische", 56K1620001 p.481), a left column whose longest
lines run 6 pt from the right one was taken as full-width lines (56K0266001 p.11), a heading wrapped over two lines
was cut into three columns at a 9 pt space (56K0191004 p.4), and the questions of an impact-analysis form were split
from their marks or joined to the "a. | b." answers beside them (56K1550001 p.85, 56K1847001 p.23).

## What Changes

Columns are measured against the page's own text (rules a to f of fix item PDF-3), in em (the median height of the
page's words) and in word spaces:

- (a) A gutter of the page is a strip at least half an em wide that four lines or more leave free, where the text after
  it starts at one x or the text before it ends at one x (to within 0.15 em), or a drawn vertical rule runs through
  it. A river of wide spaces in justified prose drifts from line to line and is no gutter. A space that spans a
  stronger gutter is evidence for that one only.
- (b) A band of one to three lines takes the page's gutters, when each of its lines leaves a real space there; it finds
  one of its own only when two of its lines line up beside it, or, when it takes no gutter of the page, the space is
  two em wide.
- (c) The lines of a band that run through a gutter (a word through the cut, or less than half an em of space) are
  full-width lines: they are cut out and read again with the gutters they leave free, and the parts between them are
  read again (an XY cut).
- (d) Each column is searched for sub-columns of its own: footnote numbers beside their notes, the "a. | b." rows of a
  form. A list mark ("1.", "b)", "III.", "001:", "-", "/") keeps its text in its column.
- (e) By definition, a band one of whose columns holds figures (two or more, half its cells) is a table, read row by
  row as one block, the cells of a row separated by a tab. Turned tables go through the same steps.
- (f) The language of each new column is recomputed by the existing step.

`EXTRACTOR_VERSION` becomes `pdftext-0.5`, so every bulk step reads its documents again on the next rebuild. The
check's own reading (PDFium, `crosscheck/pdfwords.py`) learns none of this.

## Capabilities

### Modified Capabilities

- `document-text`: columns are measured against the page's own text; tables are read row by row.

## Impact

`legislation/pdftext.py`, `tests/pdf_builder.py` (word widths, words placed one by one, justified lines), the new
`tests/test_pdftext_columns.py` (the version test moves there from `tests/test_pdftext_sideways.py`), README, the
development plan, the deployment notes. No migration. The amendment reader is not changed: a table block that spans
the middle of the page is now refused as "wide" where its cells were refused as "table".
