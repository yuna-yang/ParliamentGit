# Tasks

## 1. Tests first
- [ ] 1.1 The four tests that look for "(cid:" select not-text blocks by role; the old-text test stores a "(cid:N)" line by hand
- [ ] 1.2 Enable the test that waited for PDF-6
- [ ] 1.3 New tests: right-to-left glyph number, right-to-left letter of a mapped font, U+FFFD line, margin area, language of an area

## 2. Implementation
- [ ] 2.1 `pdfwords`: glyph numbers that lose PDFium's mark; U+FFFD lines counted
- [ ] 2.2 `rules/text.py`: margin areas counted apart; summary and docstrings
- [ ] 2.3 `about.py` wording

## 3. Measure and record
- [ ] 3.1 Before and after on copies of the work database (31 regression dossiers and 56K1328, 1619, 1775, 1778)
- [ ] 3.2 README "Verified", plan table, DEPLOYMENT
- [ ] 3.3 Full tests, `openspec validate`, migration check
