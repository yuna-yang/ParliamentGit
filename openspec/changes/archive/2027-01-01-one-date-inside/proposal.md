# Where each language ends, and what the agreement on the last paragraph rests on

## Why
In 56K0272001 the stored range holds the Dutch dating line, because the Dutch column is stored before the French one. The site leaves the line out, but the check took the later of the two ends without saying so, and a test recorded the line as text. Eight members' bills kept the date and the names, because one name is misprinted, and one resolution kept a date with a comma. In 61 of 203 agreements opened on the page both ways only took the last paragraph of the document for the end.

## What Changes
- The finder reads a list of names with a misprinted bracket or mark as signatures, and a date with a comma as a dating line.
- The check compares the last paragraph of each language and names a dating line inside the stored range.
- The check says when no second method confirms the last paragraph, and those rows are counted apart.
- Another document confirms the last paragraph only when it ends there too.
- A jump in the printed article numbers is a reason of its own; a date with a misprinted year is a dating line.

## Impact
- Specs: detected-versions, extraction-cross-check
- Code: `legislation/stagefinder.py` (`stagefinder-0.6`), `legislation/models.py`, `crosscheck/bounds.py` (`article-run-0.5`, `alignment-0.7`), `crosscheck/rules/bounds.py` (`bounds-rules-0.6`), `crosscheck/runner.py`, `reader/checks.py`, the checks page and the command's totals
- No migration. Rebuild: `find_versions`, `build_change_summary`, `read_discussion`, `cross_check`.
