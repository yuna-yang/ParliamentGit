# Design

- **The first word stays capitalised.** Only a word repeated behind a joiner may be in lower case, so a sentence that
  wraps onto a line "artikel 93 en artikel 107." is still no heading.
- **Whole line, as before.** "artikel 93 en artikel 107 van het ontwerp" does not match.
- **The wrapped form is limited** to a line that breaks off inside "(vroeger" or "(ancien", joined with exactly the next line, in committee
  reports (the dotted reader): main documents are read as before. Such a heading records its two lines, so
  the report reader keeps both lines out of its vote sentences.
- **Only "er" after a slash** (the form met); "de" would cut "15/2decies" to "15/2".
- **`ARTICLE_NUMBER` and `opening_article` share the number pattern**, so "92/1er" also opens a paragraph of a bill. No
  stored paragraph of a bill or an adopted text opens with such a number (only amendments and reports do), so
  `basis` and `discussed` stay.
- **Not read, left as they are:** "Art. 17/2/1", "Art 35 tot 44" (no full stop), "Art. 2 /1", a corrupt "Art. 131 tot
  13 5", a number with its points ("Art. 2, 1° en 2°"), dotted numbers in main documents and lists of numbers wrapped
  over two lines in commentaries (56K1754001, 56K1949001).
