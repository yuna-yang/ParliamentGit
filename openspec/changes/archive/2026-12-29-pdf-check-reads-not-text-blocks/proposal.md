# Proposal

## Why

The check side of fix item PDF-7 (`pdfium-text-0.2`, `text-rules-0.2`) was built before the first way stored blocks of
kind `not-text` (fix item PDF-6, `pdftext-0.8`). Tried against that reader it is wrong in two places:

- **False letters in unread areas.** 56K1328001 disagrees by 16 letters PDFium gives as U+067A: the glyph numbers of
  Calibri-like bullets (1658) fall on an Arabic letter. PDFium's right-to-left handling gives such a character, and the
  neutral characters beside it, without the mark "no Unicode value", so the check takes it for a letter. Reproduced
  offline with a font that gives no letters.
- **A gap in a line is not counted.** The first way now marks letters missing in a stored line with U+FFFD; the check
  counts lines with "(cid:N)" only.

A page header or footer in such a font (`margin` on the block) is no missing passage for the site, and the check does
not tell it apart.

## What Changes

- The second reading takes a right-to-left letter of a font for which PDFium gives no Unicode value elsewhere in the
  file as a glyph without a letter, never as a letter.
- pdf-text counts a stored line with U+FFFD, as one with "(cid:N)" (texts stored by earlier readers), among the lines
  with glyphs that have no letter.
- pdf-text leaves out the area of every `not-text` block whatever its margin flag and language, and counts apart the
  areas that are page headers or footers.
- The four tests that looked for "(cid:" in the stored text select blocks by role; the test that waited for PDF-6 runs.

## Versions

`pdfium-text-0.2`, `text-rules-0.2` and `heading-count-0.2` are kept: none of them has been run outside the branch's
own copies, so no stored row on the main database holds them.

## Impact

`crosscheck/pdfwords.py`, `crosscheck/rules/text.py`, `crosscheck/about.py`, `tests/test_pdfwords.py`; no model or
migration.
