# Pair the paragraphs of two versions in one alignment of the whole text

## Why
The comparison took the longest run of identical paragraphs as an anchor and paired the rest around it. A list that is printed twice, or that moved, could anchor on the wrong place, and everything between was shown as removed and added (56K1803 in Dutch: 11 paragraphs). Inside a changed stretch the first paragraph that was half alike was taken, not the best.

## What Changes
- `diff-0.4`: of all ways to pair the paragraphs in order, the one with the most identical pairs, then the most pairs at least half alike, then the highest similarity in all.
- `summary-0.4`: the stored counts are made again.

## Impact
- Specs: text-compare. Code: `legislation/diffing.py`. No migration.
- `build_change_summary 56`, `read_discussion 56`, `cross_check 56 --check change-counts`.
