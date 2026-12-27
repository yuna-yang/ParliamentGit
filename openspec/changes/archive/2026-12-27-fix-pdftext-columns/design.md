# Design

## Context

`legislation/pdftext.py` cuts the lines of a page into bands, the bands into columns at gutters, and the columns into
paragraphs. Up to `pdftext-0.4` a gutter was a strip at least `GUTTER_MIN` (8 pt) wide on whole-point bins. The fix
plan (item PDF-3) asks for rules relative to the page's own text, never a per-document threshold, and for proof that
justified prose with rivers does not become columns.

## Decisions

### The units: em and word space

`em` is the median height of the page's body words (pdfplumber gives a word the height of its type); the word space is
the median space between two words of a line, of the page, or of a band or column where that is smaller (notes at the
foot of a page are set smaller). Constants: `FLOOR` 0.5 em (the narrowest gutter), `ALIGN` 0.15 em (edges this near
are one edge), `WIDE` 2.5 word spaces, `SUPPORT` 4 lines, `CROSSING` a quarter of a band's lines, `LONE` 2 em,
`RULE_WIDTH` 2 pt.

### Rule (a): alignment instead of width (a deviation from the plan)

The plan's rule (a) says a gutter is a strip at least 2.5 times the median word space wide. 56K1620001 p.481 shows it
cannot hold: its gutter is 6.05 pt while the word spaces of the same justified lines run from 3.2 to 35.8 pt. What
tells a gutter from a stretched space is that a column has an edge: the text after the gutter starts at one x, or the
text before it ends at one x, on four lines or more, while a river drifts. So a page gutter is found from aligned
edges (or a drawn rule) with a floor of half an em; the 2.5 word-space width remains the rule for strips found
without an aligned edge (a band's own gutters). A space that spans a stronger gutter is no evidence for another one
(the indented first line of a right column, whose space reaches over the gutter). A drawn vertical rule needs only one
line with a space through it, as long as no more than a quarter of the lines beside it run through it.

A page gutter must be shown by four lines or more, counted over the bands, or the parts of bands, that take it; in a
part of fewer than four lines only lines whose space is at least `WIDE` word spaces count, so that edges lining up by
chance on two or three stretched lines of prose are no gutter.

### Where to cut

The cut of a gutter found from edges is the middle of its strip (a drawn rule's cut is the rule). An earlier version
cut just before the aligned edge; the colophon of every bill (56K1734001 p.2) then failed, where a short band's French
text starts 4 pt before the edge of the columns below it.

### Rule (b): short bands

A band of one to three lines takes a gutter of the page only when no line runs through it and every line with words on
both sides leaves at least `FLOOR` em and `WIDE` word spaces there, or at least `FLOOR` em beside an edge of the gutter
on two lines, or one line whose words end at the gutter's left edge and start at its right edge (a line of two
justified columns made a band of its own because a dense table below sets the page's pitch, 56K1468001 p.25). It
finds one of its own when two of its lines line up beside a free strip (the advisor's suggestion: a
signature beside its translation), or, when it takes no gutter of the page, when the strip is `LONE` em wide (the
heading of a slide: its source left, its number right, 56K1621001 p.40). 56K0191004 p.4: the 9 pt space of a wrapped
heading is neither. In a band of one to three lines a column is also divided at a free strip of `LONE` em: the
signatures "De griffier,  De voorzitter," in each language column (56K1089001 p.18).

### Rules (c) and (d): an XY cut

A line runs through a gutter when a word spans its cut or its words on both sides are less than `FLOOR` em apart (an
ordinary space at the cut, 56K1847001 p.23). A band takes the page gutters it allows; the lines that run through one
are cut out and read again with the gutters they leave free, and the runs between them are read again. A band that
takes no gutter as a whole is tried for a run of its lines that takes one (a question across the page above "a. | b."
answers). A run of one line takes a gutter when its space there is `LONE` em wide (each row of "a. | b." answers
alone between two questions, 56K1036001 p.24), and besides the page gutters such runs are tried at strips of the band
that all but a quarter of its lines leave free and that are `LONE` em wide (a label beside its answer under the
full-width heading of a form, 56K0569001 p.74). Each column is then searched for gutters of its own that no line of it runs through (sub-columns). The plan
describes (d) as a pass per column; the recursion does the same with the same rules.

Gutters that a band takes but that no line shows apart from a stronger one are dropped (`_distinct`): the indent of a
numbered list, promoted to the page, otherwise met the wide space between two centred titles and cut a title line
out (56K0949009 p.1). A gutter whose left column holds nothing but list marks, on the lines that do not run through it,
is dropped (`_without_marks`): the mark stays with its text, its sign set apart or not ("002 :", 56K1619009 p.1). A footnote's bare number is no mark: the numbers keep a
column of their own, as the amendment reader expects.

### Rule (e): tables, by definition

Section 6 of the plan defines that a table is read row by row. A band is a table when one of its columns holds at
least two figures (a cell of at most three words, digits with signs and separators, three digits or a decimal
separator; a line listing NACE codes, 56K1178004 p.3, is no figure) making up half its cells;
it is then one block, the cells of a row separated by a tab. This is a separate commit so that it can be taken back
alone. The check (`crosscheck/pdfwords.compare_page`) splits stored lines on line ends only and PDFium's letters have no
tab, so table rows stay "apart" in the check until it learns the definition (fix item PDF-7).

### Rule (f)

The language of each column is recomputed by the existing step; nothing new.

## Risks and limits

- Bands are still cut where the space between two lines exceeds 1.45 times the page's median line pitch, as in 0.4;
  on a page whose dense table sets that pitch, every line of prose is a band of its own and leans on the short-band
  rules.

- Diagrams with labels scattered over the page (56K1782001 p.32) are read in fewer columns than by 0.4.
- The abbreviations list of every colophon and the signature block of a transmitted text are now read as their codes
  or names beside their meaning, in more columns; their text is the same.
- The amendment reader refuses a table block that spans the middle of the page as "wide" rather than its cells as
  "table".
- `drawn_boxes` takes every thin line or rectangle as a rule, white ones too.
