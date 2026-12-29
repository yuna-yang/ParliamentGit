# Proposal

## Why

The cross-check of the text read from each PDF (pdf-text) compares the stored text (pdfplumber) with a second reading
of the same file by PDFium (`crosscheck/pdfwords.py`). Items PDF-1 and PDF-2 made the first way store only the letters
a reader of the printed page sees, each once, and in its own reading direction. The second way did not follow, and the
diagnosis of legislature 56 and the reports of PDF-1 and PDF-2 name what it still gets wrong:

- **Letters that are not painted.** PDFium gives every letter the file holds: letters in render mode 3, letters outside
  the clipping area in force (the pasted annex of 56K1243003, 006 and 010, whose hidden "Nr. 8 van de heer Van
  Quickenborne" made 1,258 letters only in PDFium in each after PDF-1, and a phantom amendment 8 in the heading count,
  pattern amd:A8), white letters on a white page (56K1468001, 221 letters; 56K1550006, "Total pages: 1"), and letters
  outside the page box.
- **Copies drawn on the same spot.** 56K1923001 draws an annex twice at the same place from p.85, and the gradient
  headings of 56K1225001 are drawn twice: PDFium keeps both copies (21,039 letters only in PDFium for 56K1923001).
- **Coded passages** (pdf:T3, 30 rows). For a font without a character map PDFium gives the glyph numbers as letters
  ("Z/ĨŽƌŵƵůŝĞƌ" for "RIA-formulier"), and the check counts them as letters, so these rows disagree by hundreds of
  thousands of characters. The module's docstring says "neither reader can give its letters", which is not what the
  code does.
- **Hyphen at a line end** (amd:A3, 4 amendment-numbers rows). PDFium writes U+0002 for a hyphen at a line end and no
  line end after it, so "supplémen\x02Nr. 7 van de heren …" hides a heading from the heading counter.
- **Overlapping text layers** (pdf:T7, 5 rows). Two texts drawn over each other interleave letter by letter in both
  readers, in different orders. Neither reading can be right; the row is not comparable, and must say so.
- **Tolerances.** pdf-text tolerates 0.1 % of the characters and 1 % of the lines. The diagnosis found 117 tolerance
  rows that hold 1,716 lines of two columns read as one: wrong text hidden by a share.

## What Changes

- `pdfwords.read_pages` keeps only letters PDFium itself shows to be painted, decided by PDFium's own data: the text
  object's render mode, the page box, and, for a letter whose object is clipped or whose colour is near white or
  transparent, whether rendering the page with that object hidden changes the pixels inside the letter's box. A letter
  of the same character drawn again over a letter kept is left out once. A glyph PDFium marks as having no Unicode
  value is not a letter. PDFium's hyphen mark U+0002 becomes a line end.
- New `pdfwords.read_document` gives, per page, that text with what was left out and why, and the spots where
  different letters are drawn over each other. `read_pages` stays the text of each page, so the heading counter reads
  the same painted letters.
- The heading counter (`crosscheck/sheets.py`) splits lines at U+0002 as well as at CR and LF.
- The pdf-text rules (`crosscheck/rules/text.py`):
  - leave out of both counts the area of every stored block of kind `not-text` (the contract item PDF-6 stores for a
    passage whose font gives no letters) and the font codes "(cid:N)" the first way still stores before PDF-6;
  - count a stored line that does not stand as one run, and whose share of its block's height meets a spot of
    overlapping letters, apart; count letters PDFium reads in a `not-text` area as letters only it gives;
  - look each cell of a stored table row (cells held apart by a tab, the plan's definition of pdf:T1 that PDF-3 gives
    the first way) up as its own run;
  - store a row with nothing left to compare, because every page with text is coded, as not comparable, reason class
    `coded-font`; a row whose only differences are overlapping lines as not comparable, `overlapping-layers`;
  - set `TEXT_CHARACTERS` and `TEXT_LINES` to 0 (CP-1 may raise one to a named, measured residual), and
    `COVER_PAGES` as measured on the rebuilt regression dossiers.
- Versions: `pdfwords.READER` pdfium-text-0.2, `sheets.COUNTER` heading-count-0.2, `text-rules-0.2`. Every pdf-text and
  amendment-numbers row is computed again.
- The page of the checks (`crosscheck/about.py`) says what the second reading leaves out and names the new reason
  classes. This file is outside the item's list in the fix plan; the change is limited to the pdf-text and
  amendment-numbers entries, because the page must not state a tolerance the rules no longer have.

## Capabilities

### Modified Capabilities

- `extraction-cross-check`: the second reading of a PDF gives the painted letters once; pdf-text leaves coded passages
  and overlapping layers apart and has no share tolerance; the heading counter ends a line at PDFium's hyphen mark.

## Impact

`crosscheck/pdfwords.py`, `crosscheck/rules/text.py`, the line splitting in `crosscheck/sheets.py`, the pdf-text and
amendment-numbers entries of `crosscheck/about.py`, `tests/pdf_builder.py` (an extra font), the new
`tests/test_pdfwords.py`, README, the development plan, the deployment notes. No migration, no new dependency.
Nothing in `legislation/` changes, and no rule of `legislation/pdftext.py` is imported or copied.

Merge order: after PDF-6, because the pdf-text rules read PDF-6's `not-text` blocks. Everything else works before.
