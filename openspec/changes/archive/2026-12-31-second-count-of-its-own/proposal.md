# Count changed paragraphs a second time from the stored lines on

## Why
The second count of the check took its paragraphs from the function of the first and paired without order, by other definitions. An error in how a text is cut into paragraphs was common to both and stayed invisible, and a tolerance of 2% hid what the definitions made different.

## What Changes
- `second-count-0.2`: the second count follows the same definitions as the comparison and shares none of its code: it cuts the stored lines into paragraphs, reads headings and notes, measures and pairs by procedures of its own.
- `counts-rules-0.3`: five counts, no tolerance, and the paragraphs themselves are compared; the row says which counts differ and by how much, and whether the two ways cut the text differently.

## Impact
- Spec: extraction-cross-check. Code: `crosscheck/counts.py`, `crosscheck/rules/counts.py`, `crosscheck/about.py`. No migration.
- `cross_check 56 --check change-counts`.
