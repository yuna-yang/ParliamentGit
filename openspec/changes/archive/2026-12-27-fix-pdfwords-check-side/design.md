# Design

## Context

`crosscheck/pdfwords.py` reads each page with `textpage.get_text_bounded()` and compares letters and lines with the
stored blocks. After PDF-1 (pdftext-0.3) the first way leaves out letters in render mode 3, letters outside the
clipping area in force, white letters on a white page, letters outside the CropBox and a letter drawn again at the same
spot. PDFium's text page keeps all of these. The check must decide by its own means what is painted, and must not import
or copy a rule of `legislation/pdftext.py` (fix plan section 1.6).

Probes on the archive (PDFium 161.0.8216.0 through pypdfium2 5.16.0):

- 56K1243006 p.10: the hidden "Nr. 8 van de heer Van Quickenborne" is black, render mode 0, and its text object has a
  clip path (one path, box 48,354-547,636 in page space) that the letters lie outside. The visible text of the page
  has no clip path at all: PDFium drops a clip that contains its object, so "has a clip path with at least one path" is
  the mark of a letter a clip may cut.
- Inside a form XObject the clip path PDFium returns is in the form's space (0,0-200,100 for a form drawn at
  100,300), while the letter boxes are in page space. The geometry of a clip is therefore not used.
- `FPDFText_HasUnicodeMapError` is 1 for 88 % of the characters of 56K1778001 p.7 (an Identity-H Calibri subset with no
  ToUnicode and no cmap) and 0 on every page of 56K1550001. A synthetic Type0 font with Identity-H and no ToUnicode
  reproduces it: PDFium gives "Z/\x04" with the flag set, pdfminer "(cid:90)(cid:47)(cid:4)".

## Decisions

### What is painted: PDFium's object data, and a rendering for the doubtful letters

For each character of PDFium's text page (`FPDFText_GetTextObject`, cached per object):

1. Render mode 3 (`FPDFTextObj_GetTextRenderMode`): left out, reason `invisible`.
2. Centre of its box (`FPDFText_GetCharBox`) outside the page's crop box: left out, `off-page`. No margin: the centre
   decides.
3. A letter is **doubtful** when its object has a clip path with at least one path, or its paint colour (the fill,
   or the stroke for the stroke-only modes) is near white (every channel at least 192) or not opaque. Render mode 7
   (fill and add to the clip) is not doubtful and is kept: PDFium attaches such a text clip to the shape painted next,
   so hiding the text changes no pixel and the test below would drop text that is painted. On a page with doubtful letters the page is rendered twice in colour at
   72 dpi, once as it is and once with the doubtful text objects set to render mode 3. A doubtful letter is kept only
   if the two images differ inside its box (at least one pixel), else left out, `not-painted`. This one test covers a
   clip of any shape and in any form, white on a white page against white on a dark filled or stroked shape, an image
   or a shading, and a doubtful letter under a shape painted after it.
4. A letter of the same character whose box overlaps a letter already kept by at least 80 % of the smaller box is
   left out, `repeated` (the copy drawn later). This is not PDF-1's rule (same font and size, within a tolerance and
   half a width): it compares PDFium's own glyph boxes, whatever the font. Measured: the copies in 56K1921001,
   56K1626001, 56K0651001 and 56K1225001 overlap by 0.97 to 1 with centres within 0.1 pt; the second text layer of
   56K1821001 p. 157, drawn 1.3 to 2 pt off, overlaps by 0.53 to 0.73 and is not a copy (it is a layer, below). PDFium
   itself already gives a letter overprinted at once for a bold effect only once; the rule catches a page, a passage
   or a letter drawn again later.
   The letters PDFium gives for one glyph (a ligature such as "ﬀ" as "f" and "f") follow each other with exactly the
   same box. They share a glyph number and are never copies of each other, nor a spot: before this was seen the rule
   left out the second "f" of every "ff" ligature (200 letters of 56K1921001, 414 of 56K1626001).
5. A glyph with `FPDFText_HasUnicodeMapError`: not text, counted as `coded`.

Generated characters (spaces and line ends PDFium adds; they have no text object) and every whitespace character are
kept as they are and never judged: a space has no ink, so the rendering test would call a space between painted
letters not painted. U+0002, PDFium's mark of a hyphen at a line end, is written as a line end.

Rendering costs time, so only pages with a doubtful letter are rendered. A letter that is not doubtful is never
rendered: a black letter under a white box drawn later is kept, as in the first way (a stated limit of both, pdf:T7).
A text clip set by an earlier text object in modes 4 to 7 is no clip path and makes no letter doubtful (limit).

Alternatives rejected: testing the clip path's box against the letter (wrong in forms, see Context); pdfplumber-like
background search over the page objects (that would mirror the first way's algorithm); rendering every page (the
test's cost on pages that cannot hold a hidden letter).

### Coded passages: PDFium's own flag, and the not-text contract with PDF-6

**Contract for PDF-6.** A passage whose font gives no letters is stored as one `TextBlock` per area with
`role = "not-text"` (8 characters, the field's length), the page, and its area in `x0`, `top`, `x1`, `bottom`: the
coordinates of every stored block (points, x from the left and top from the top of the page as the first way gives it,
turned by /Rotate: pdfplumber's frame, with its shift for a MediaBox that does not start at 0 0). Its `text` is the reason ("the font of this passage gives no letters (font <name>)");
it is never compared as text. Nothing else about the block is read.

**The check.**
- Stored side: a `not-text` block is left out of the lines and the letters; in other blocks the codes "(cid:N)" the
  first way writes before PDF-6 are left out of the letters, and a line holding one is counted as coded (as now).
- PDFium side: a glyph with the map-error flag is left out of the letters (`coded`). A painted character whose box
  centre lies in a stored `not-text` area is left out too (`in_not_text`); those that are letters or digits without the
  flag (`readable_in_not_text`) count as letters only the second reading gives, so the row disagrees: the first way may
  have dropped readable text there (review of 2026-12-27; before, they were only counted in the detail and the row
  could agree).
- A page with a coded passage (a stored line with "(cid:N)", a glyph PDFium flags, or a not-text area) is a coded page;
  the count and the summary name such pages (review of 2026-12-27: the text said "every character" and the code counted
  a page with any coded passage; the text now says what the code does).
- A row with coded pages and nothing else to compare (no letter left on any page in either reading) is not
  comparable, reason class `coded-font`. Otherwise the rest is compared and the coded pages are named in the detail.

A box of PDFium is placed where the stored blocks place the same letters, and a not-text area back into PDFium's page
space, by the page's MediaBox and /Rotate as measured on pdfplumber's output (tests on four turns and three MediaBoxes,
one of them starting at 10 20 and one at -30 -40). The first version stopped with an error on a turned page with a
not-text area and placed spots without the turn, and with the MediaBox's origin subtracted, which pdfplumber does not do
(review of 2026-12-27). No page of the archive is turned (PDF-1's scan of 6,277 files).

### Overlapping layers

After the painted filter, PDFium letters and digits of different characters (case folded) whose boxes overlap by at
least `LAYER` (0.1) of the smaller box mark a spot of overlapping letters; the spot is the union of the two boxes,
turned top-down. Measured: on every page of 44 documents of agree and tolerance rows no two such letters overlap at
all; the page number "10" drawn half over the footer of 56K0659001 p. 32 overlaps "DE" by 0.13 to 0.19 (a first rule,
the centre of one letter inside the other's box, missed it); the two layers of 56K1821001 p. 169 overlap by up to 1.
Two letters of one glyph (a ligature) and a letter and the two glyphs just before it in PDFium's order are passed
over: an italic "ij" set tight reaches over its neighbour (56K1923003 p. 9, 56K1550006 p. 10, 56K1626005), and in "lij"
over the l across the narrow i (56K1921001 p. 267, 56K1244001 p. 253), while two texts drawn over each other are not
neighbours in the order of the file. Letters of two lines that touch (the descenders of a large line over a small line
under it, 56K1386001 p. 6) and a letter hidden under a box beside a visible one (56K1243003 p. 12) are spots too; there
the stored lines stand as runs, so nothing is counted as layered.
A stored body line that does not stand as one run, whose share of its block's height meets such a spot, is counted as
`layered`, not as apart. A stored block has one box and no box per line, so each printed line of a block, from the top,
gets an equal share of its height (review of 2026-12-27: with the whole block's box, a spot on one line made every line
of its block that does not stand as a run layered, however far from it). Two texts drawn over each other on one line are
stored as one interleaved line, so the share holds. Measured on the 110 documents: 6 lines of 56K1821001 moved from layered to apart
(477 to 471); 3 are its Dutch text stored twice, rightly apart, and 3 lie on layered pages with their spot just
outside the line's equal share: 2 on p. 170 by 3 to 4 pt in a block whose lines are not evenly spaced, 1 on p. 171
whose nearest spot is on the next line (residual; it errs towards a disagreement). The same uneven spacing can put a
spot in the share of a neighbouring line, which would count that line as layered (towards not comparable): the 471 layered
lines of 56K1821001 were not checked line by line for it, so it is not excluded.
Text set sideways on an upright page (landscape tables) is stored with the lines of a block side by side, so a share
of the block's height is no line (a probe with six sideways lines: a spot on the last line fell in the shares of the
lines before it). A spot is therefore given only where both letters read across the page as stored: PDFium's matrix of
the character (`FPDFText_GetMatrix`: text matrix and every transformation in force), turned by /Rotate, within
`ACROSS` (1 degree) of the page's width, either way. Other pairs are counted (`sideways_spots`, `spots_sideways` in the
detail) and give no spot, so the lines there count apart. On the 110 documents: 0 such pairs. A row whose only differences are layered lines is not comparable, reason class `overlapping-layers`.
Letters only: an accent drawn over its letter is no letter and does not count.

### Table cells

The plan's definition of pdf:T1: the first way (PDF-3) reads a table row by row with a tab between the cells, and the
check looks each cell up as its own run, since PDFium gives the cells in the file's order. A stored line is split at
tabs; each cell of `MIN_LINE` letters or more counts as one line and must stand as one run; shorter cells count on
their letters only. No stored block holds a tab before PDF-3 (0 on the work copy), so nothing changes until then.

### Tolerances

`TEXT_CHARACTERS` and `TEXT_LINES` become 0. The code that compares a share stays, so CP-1 can set a named residual
it measures. PDF-7 is merged after PDF-6, so the first way then has every reading fix of the series; what remains
within the old shares is wrong text (columns read as one line, a character off its line) that a share hid.
`COVER_PAGES` is kept or dropped as measured on the rebuilt regression dossiers (see tasks).

### Versions and digests

`READER` pdfium-text-0.2 changes the digest of every pdf-text and amendment-numbers unit; `COUNTER` heading-count-0.2
and `RULES` text-rules-0.2 as well. The pdf-text digest also takes the not-text areas of the stored text: they are part
of the stored text, which the extractor version already covers, so no new input is needed.

### Files outside the item's list

`crosscheck/about.py` imports the tolerance constants and states them; with 0 it would print "at most 0.0 %". Its
pdf-text and amendment-numbers entries are changed to say what is left out and what is not comparable. No other file
outside `crosscheck/pdfwords.py`, `crosscheck/rules/text.py`, `crosscheck/sheets.py` and the tests changes.
`tests/pdf_builder.py` gains an optional extra font, for a coded passage.

## Risks

- A doubtful letter drawn in a colour equal to the area under it but visible by another means (an outline in render
  mode 2 with a stroke of the background colour) is judged by the image, which is what a reader sees.
- At 72 dpi a letter smaller than about 1 pt may change no pixel. None is known; such a letter is only doubtful if it
  is clipped or near white.
- A layer drawn so that its letters alternate with the other text's in the file's order would be passed over as
  neighbours. None is known.
