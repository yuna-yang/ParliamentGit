# Design

## Context

`legislation/pdftext.py` reads a page in four steps: words to lines, lines to bands, bands to columns, lines of a
column to paragraphs. Steps 1, 2 and 4 used two measures: a tolerance of 3.5 pt on the tops of words, and the median
of all distances between tops on the page. pdfplumber gives a word a box as high as its type size.

## Decisions

- **Lines by overlap, tallest first.** Founding lines with the tallest words makes the box of a line the box of its
  main type, whatever stands raised or lowered in it. The share of 0.5 is "most of its box". Two guards, both from the
  geometry of this corpus: a line 2.5 times as tall as the word is not its line (a 30 pt ">" beside 7.6 pt lines,
  56K1538001 p.202), and a smaller word does not join a line that already holds a word at its place (two small lines
  beside one tall word).
- **Rows printed over each other stay two.** Two words of one line never stand at the same place from left to right,
  so a word on another baseline (more than 0.15 of its height) there is another line (letter-spaced titles 4 pt
  apart, 56K0853007 p.86; overprinted text, 56K1859001 p.391).
- **White between lines.** A blank line needs white: less than half a type height between two boxes holds none,
  however tight the pitch measured (headings of a sideways table set closer than their type, 56K0853007 p.83). Not
  asked of a tall sign, whose box overlaps its neighbours.
- **The line's type height is that of its largest type**, not the median: in small capitals most words of a line are lower
  than the type (title pages, 56K0651001 p.1).
- **Distances from the foot of the line.** Between lines of one size tops and feet give the same distance; between
  sizes, tops move with the size (0.79 of it above the baseline), feet do not (0.21 below). Only where one line is 2.5
  times as tall as the other are tops compared.
- **Pitch per type height**, between lines that run under each other: footnotes and table rows in small type no longer
  set the pitch of the body, and two language columns on other baselines do not make each other's distances small.
- **The smallest frequent distance**, not the median: on a signature page most distances are blank lines. Frequent is a
  fifth of the distances of that type height and two at least; distances within 1.25 of each other count together (the
  median of the group is the pitch).
- **Double spacing** (2 type heights and more between baselines) is told from blank lines by whether the lines are
  full. A page of short lines a blank line apart has none that are full; running text has most. 3 type heights and more
  is no leading.
- **A line of justified text closely followed runs on.** An empty line needs at least two type heights from line to
  line, so such a line is continued by a next one that stands closer. This guards against the one pitch per type height
  of a page being taken from other text of the same size (6.8 pt footnotes 8.2 pt apart under a quoted letter set
  12.3 pt apart, 56K1754001 p.298). "Justified" is measured: three line ends or more within 0.5 pt, and the line spans
  half the text's width (a cell that ends at its column's edge does not). A first form, "the next word would not fit",
  joined rows of tables and lists and was dropped.
- **Printed spaces stay.** A raised or lowered letter is joined to its neighbour only where no space character stands
  between them ("Chapitre 1er – Corrections", 56K1127001 p.24).
- **A row of a table alone is still a row.** A blank line between rows now ends the band, so a column no longer has two
  figures in it: two columns holding nothing but figures make the band a table (56K0216001 p.33, 56K0530004 p.61).
- **A line's type height comes from its letters**, not from the word box: a call raised behind a word ("(AIA)33") makes
  the box 9.7 pt in 8.5 pt type and would split the paragraph (56K1754001 p.344). Mirrored letters have only their box.
- **A line lower than 1 pt ends no paragraph.** The corpus holds 0.1 pt digits at footnote anchors. They are painted,
  so they are kept (dropping them belongs to the rule on what is painted, and both second readings see them), at the
  end of their paragraph so that they cut no sentence in two (56K1754001 p.86).

Alternative not taken: comparing with PDFium's lines. The rule of the item is that every change is justified from the
PDF's geometry; the second reader stays an independent check.

## Risks / Trade-offs

- Justified lines beside a dense table that stand closer than two type heights are one paragraph per column; the
  existing spec's scenario of such lines split one by one now needs two type heights or more.
- A page whose running text is set double and mostly in one-line paragraphs shows no full lines: its lines become
  paragraphs of their own.
- A row of a table that stands alone and holds fewer than two columns of figures is stored cell by cell, each a block
  of its own; the reading order stays row by row.
- A paragraph set apart by less than an empty line after a justified last line now runs on into the next.
- A label centred between two header rows of a table, covering less than half of either, is now a line of its own.
- Stacked small text beside a tall word (signature stamps) stays unreadable, as before.
