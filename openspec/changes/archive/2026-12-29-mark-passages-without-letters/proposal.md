## Why

Some PDFs hold text in a font that gives no letters: no ToUnicode map and no character map in the embedded program
(Word-made annexes with Calibri, Source Sans Pro). The reader stored "(cid:90)(cid:47)..." for it, and the site showed
those codes as words of the document, compared them, searched them and counted them. 39,982 stored blocks in 66 texts
of legislature 56 held such codes (local database, 2026-12-28).

## What Changes

- A passage whose font gives no letters is stored as one block of role "not-text" with its area and the reason
  "the font of this passage gives no letters (font <name>)". No stored text holds "(cid:N)". Where only some glyphs
  of a line are unreadable, the line keeps its readable words with one mark "�" for each gap, and each gap's area is
  a not-text block.
- A glyph that still tells what it is keeps its meaning: one with an empty outline in the embedded program is a space;
  a Wingdings or Symbol bullet, box, tick or arrow, known by its outline, takes the character the published tables
  give its code. No glyph table is guessed for a text font.
- Text the file declares for such a glyph (ActualText) is used first, as before.
- Every reader of the stored blocks treats a not-text block as a passage that could not be read: the document page and
  its XML, the comparison, the change counts, the passages under article headings and their API, vote sentences,
  amendment reading, the paragraph table and frozen releases.
- Extractor version pdftext-0.8; XML schema version document-2.

## Impact

- New module `legislation/pdfglyphs.py`; changes in `legislation/pdftext.py` and in the consumers of `TextBlock`.
- Migration `legislation.0011` (a new choice of `TextBlock.role`, no change of data).
- Stored texts change only when they are read again (`import_texts`, `import_reports --archive-only`).
- The second reader of the pdf-text cross-check is item PDF-7 (branch `fix/pdfwords-check-side`); until it is merged
  that check counts the letters of the reason as stored text on the affected pages.
