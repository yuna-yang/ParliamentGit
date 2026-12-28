# Proposal

## Why

The PDF reader grouped words into lines and lines into paragraphs with two vertical measures that are wrong for the
page. A word joined a line when its top was within 3.5 pt of the line's top, so the subscript 2 of "CO2" and raised
footnote calls fell onto lines of their own ("50 gram CO per kilometer" with "2 2" under it, 56K0963020 pp.9-13 and
56K1127009). A paragraph ended where a distance was more than 1.45 times the median distance of the page, which on a
signature page is itself the distance of a blank line, so the dating line ran into the text above and below it
("Art. 3 ... Gegeven te Brussel, 2 mei 2026 FILIP VAN KONINGSWEGE ...", 56K1550001 p.123). The cross-check of the
extraction (pdf-text) reports the first as words of the second reading that the stored text lacks (pattern pdf:T6a),
and the second makes a stored block that no other reading has (pattern pdf:T8).

## What Changes

- A word belongs to the line whose extent from top to bottom covers most of its box (more than half of it). The
  tallest words found the lines, so a subscript, a raised footnote call or a figure set small joins the line it stands
  on. A smaller letter that touches its neighbour is part of the same word ("CO2").
- The pitch of lines is measured per type height, between lines that run under each other: the smallest frequent
  distance, of the column and else of the page; without one, the height of the type itself. A distance that holds an
  empty line is a pitch only where the text is set double: most of the lines above such distances are full.
- A distance of more than 1.45 pitches is a blank line: it ends a paragraph and a band, unless the line above is a
  line of justified text and the next stands less than two type heights below it.
- A band two of whose columns hold nothing but figures is a table row, even alone between blank lines.
- The extractor version is `pdftext-0.6`; stored texts are read again by `import_texts`.

## Capabilities

### New Capabilities

### Modified Capabilities

- `document-text`: how words are grouped into lines, and lines into paragraphs and bands.

## Impact

`legislation/pdftext.py`; tests; every text stored with an earlier version is replaced when `import_texts` runs, with
the version finder, amendment reader, report readers and cross-check that follow it. No schema change, no new
dependency.
