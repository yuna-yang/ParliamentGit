# Start the run of articles at the first division

## Why
The run of numbered articles started at article 1, the stored version at the heading of the first chapter above it. A
tolerance of 6 paragraphs hid that difference in 257 documents of legislature 56, and with it any real difference of that
size. Two adopted texts of a code number their articles by book ("Art. 1.12") and were read wrongly. A King's line printed
without its comma and the order to publish the law were taken for text.

## What Changes
- The run starts at the farthest heading right above article 1 that numbers a first division (1, I, 1er, eerste, premier).
- Decimal numbers are read as book and article, only where no plain article 1 is printed.
- "Gegeven te Brussel 18 januari 2026," without its comma closes a run; the closing line of a treaty ("Gedaan te") does not.
- The order to publish the law ("Kondigen deze wet af") is no part of the text.
- The list of the dossier's documents is printed around a text, for the shared wording.
- There is no tolerance at the start any more.

## Impact
`crosscheck/bounds.py` (`article-run-0.2`, `alignment-0.4`), `crosscheck/rules/bounds.py` (`bounds-rules-0.3`), the texts on
the check and dossier pages. Every version-bounds row is made again once.
