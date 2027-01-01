# Leave notes at the foot of a page out of the counts, and join a paragraph that a page cuts

## Why
Notes at the foot of a page were compared as paragraphs of a bill, and the number that calls a note as a part of the word before it: one note more made every later call a change ("Enabel8" against "Enabel3"). A paragraph cut by a page was joined only when it went on in lower case, so a half that begins with a name, a year or "§ 3," stood alone. Both ways of the check read the same text, so it could not see either.

## What Changes
- `diff-0.6`, `summary-0.6`: a stored footnote is no paragraph of a version; the number that calls it is shown raised and not compared; a paragraph cut by a page is one paragraph when the last line over the cut is full, unless what stands before or behind the cut is a heading, a caption, a table, a list mark or the start of a sentence.
- `second-count-0.3`, `counts-rules-0.4`: the check does the same in its own code, from the versions with their notes.
- An article number with a suffix behind its second part ("Artikel 15/10bis van dezelfde wet") is read whole, so a reference is no longer taken for a heading.
- The comparison page, the counts and the overview say so.

## Impact
- Specs: text-compare, change-overview, document-text, extraction-cross-check.
- Code: `legislation/notecalls.py` (new), `legislation/diffing.py`, `legislation/models.py`, `legislation/matching.py`, `crosscheck/counts.py`, `crosscheck/rules/counts.py`. No migration.
- The finder still measures a version with its notes, so no version changes.
- `build_change_summary 56`, `read_discussion 56`, `cross_check 56 --check change-counts`, on texts read by `pdftext-0.10`.
