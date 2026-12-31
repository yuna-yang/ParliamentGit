# Count moved paragraphs, and pair by the note the Chamber prints

## Why
Both ways of counting changed paragraphs need one definition of "the same paragraph", "the same article" and "moved". Today a difference only in spaces ("etla" and "et la") counts as rewording, a chapter is paired by its number although its title stands elsewhere, the note "(vroeger art. 3)" is not used, and moved text counts twice, as removed and as added.

## What Changes
- `diff-0.5`: spaces and capitals make no difference; similarity is the longest common sequence of words; the number of a division is joined to its title; a printed note of a former number names the partner; what is left and at least 80% alike is "moved".
- `summary-0.5` with a count of its own for moved paragraphs, on the pages, in the interface and in the sample for a human reading.

## Impact
- Specs: text-compare, change-overview, article-discussion. Code: `legislation/diffing.py`, `reader/`, `releases/export.py`, `crosscheck/rules/counts.py`. Migration `legislation.0016_change_summary_moved`.
- `build_change_summary 56`, `read_discussion 56`, `cross_check 56 --check change-counts`.
- The check's own count follows the same definitions in the next item (CNT-3); until then it still counts moved text as unchanged or reworded.
