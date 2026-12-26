# Design

## Where the letters are left out

pdfplumber reads a page through pdfminer, whose interpreter ignores clipping paths (`W` and `W*` do nothing) and
whose letters do not carry the text render mode (pdfplumber copies only a fixed list of attributes). The rules
therefore act while the page is drawn, in two pdfminer subclasses built on first use in `legislation/pdftext.py`:

- `Interpreter` (of `PDFPageInterpreter`) keeps the clip in force as a box in device space. `W`/`W*` narrow it to the
  bounding box of the current path under the current matrix; q/Q save and restore it with the rest of the graphics
  state; `Do` of a form narrows it by the form's `BBox` under the form's matrix and the sub-interpreter starts from it;
  `sh` records the clip as painted ground; before each text-showing operator it hands the clip to the device.
- `Device` (of pdfplumber's `PDFPageAggregatorWithMarkedContent`, so marked-content tags stay) lets pdfminer place
  every letter of a string, then removes the letters that are not painted. Their advance has already moved the text
  position, so the letters after them stay in place. Filled shapes of a colour other than white, the segments of lines
  stroked in such a colour, and images, are recorded as ground in drawing order. The device also drops a letter whose
  centre lies outside the page's CropBox (within the MediaBox, with a 2 pt margin), the box mapped by the same matrix
  pdfminer places the letters with, /Rotate included (review follow-up: pdfplumber's `page.cropbox` swaps the axes of
  a turned page without turning the box, so against the letters it lay on the wrong side at 90 and 180 degrees for a
  crop on the width, and at 180 and 270 for a crop on the height).

`painted_page(pdf, page)` runs these on a page, gives pdfplumber the resulting layout (pdfplumber reads a page's chars
from its cached `_layout`; the version is pinned in `uv.lock` and the tests fail if that changes), then keeps each
letter once (`_once`). It also returns how many letters each
rule left out, for probes; nothing of it is stored.

## Order

Paint and clip first, then the page box, then the duplicates. The duplicate rule keeps the first letter drawn: if it
ran first and kept an invisible copy, the later filters would remove the visible letter as well.

## Duplicates measured directly, not by pdfplumber's dedupe_chars

The plan named `page.dedupe_chars(tolerance=1)`. A first rebuild of the regression dossiers with it lost letters that
PDFium gives and a reader sees: 11 on 56K1243001 p.171. pdfplumber clusters the tops of letters of the same text,
font and size transitively (each within 1 pt of the next), then the x0 within each cluster the same way. In a rotated
table every letter of a printed line has the same x0, and letters "e" of other lines whose tops lie between two "e"s of
one line chain them into one cluster, though they are 5 pt apart. `_once` applies the same rule (same text, font, size
and direction; within 1 pt in x0 and in top) against each letter already kept, through a grid of 1 pt cells, never
through a chain. A test builds that chain and checks that pdfplumber's function merges a letter and `_once` does not. The distance is
also bounded by half the letter's width: in 4 pt type the two letters of "ll" stand less than 1 pt apart, and the
overprints measured lie 0 to 0.4 pt apart.

## Clipping, beyond the plan's rule

The plan named render mode 3 and white-on-white. The regression case 56K1243006 p.10 is neither: every letter there is
in render mode 0 and black. The page draws `48.189 353.765 498.898 282.52 re W n` under `/PlacedPDF` and the line
"Nr. 8 van de heer Van Quickenborne" lies at y = 252.8, below the clip; PDFium's rendering shows nothing there. The
diagnosis of amd:A8 names clipping ("or clipped") as part of the fix, so the clip is honoured. It counts by bounding
box: a letter inside the box of a curved clip but outside the curve is kept (the safe side: no visible letter is lost).

## Render modes

Only mode 3 counts as not painted. By the PDF standard a letter in mode 7 paints nothing itself but becomes the
clipping path, so what is painted next (a shading, a picture) shows through its shape and the reader sees it. Such a
letter is kept. That is the reason from the standard, not from these documents: no letter in mode 3 or 7 was found in
the 46 texts of the regression dossiers, in 56K1923001 or in a random sample of 30 stored texts (405 pages), so
neither rule has a case on real data yet. The gradient slide headings of 56K1225001 are not drawn in mode 7: they are
drawn twice and clipped, and the clip and repeat rules take them (p. 29: 520 letters clipped, 65 repeated). A scanned page with an OCR layer (letters in mode 3 over the picture) would lose that layer; none
is known in legislature 56, and keeping such letters is a choice left to the owner.

## White

"A fill equal to the background" is judged against what was painted under the letter's centre before it: the page is
white until a filled shape of another colour, an image or a shading covers the spot. White is gray 1, RGB (1, 1, 1),
CMYK (0, 0, 0, 0) or the same in an ICC space; any other colour space counts as ink. The footer of every Chamber page
prints white figures on a black box, which stay. A line stroked in another colour counts as well (review follow-up):
each segment of the path as a box widened by half the line width under the current matrix, so a thick bar drawn with
`S` carries its white heading, while the inside of a thin stroked frame stays white page (white letters there are
still left out). The box of a diagonal segment is larger than the line: the same bounding-box limit as clipping. A letter covered by a shape painted after it is kept (that is the
overlapping-layers pattern pdf:T7, out of scope).

## Measured on the archive

`var/probe/pdf1.py` (git-ignored) reads each regression page with pdftext-0.2 and the working tree; numbers are in
README "Verified".
