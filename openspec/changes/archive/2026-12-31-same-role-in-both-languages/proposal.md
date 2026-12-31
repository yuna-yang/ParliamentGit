# Give a paragraph of an amendment one role in both languages, and say what was left out

## Why
A comparison of 75 amendments with the printed page found 2 wrong and 6 doubtful. The start of a table stood in the justification. The same passage was proposed wording in one language and instruction in the other (18 amendments), and a footnote was one in one language only (22) or in neither (37). A graph was called a table. An amendment read without a table or an annex could be taken for complete.

## What Changes
- `amendments-0.8`: one role for a paragraph in both languages; a table begins at its header row and takes all its cells; the notes give the first words of what was left out and name every document of an annex.
- The API and the CSV get `incomplete`; the note on annexes to all amendments is on each of them.
- `signatories-0.3`: no nearest name when another person's is only one letter further.

## Impact
- Specs: amendments, extraction-cross-check. Code: `legislation/amendments.py`, `legislation/models.py`, `releases/`, `crosscheck/signatories.py`, the page of the amendments. No migration.
- `import_amendments 56 --archive-only`, `match_names 56`, `cross_check 56 --check amendment-numbers --check sheet-signatories`.
