# Mark the parts of a main document as they are printed

## Why
Five main documents of legislature 56 disagree in the check "document-parts". In three the headings print a second preliminary draft or opinion ("VOORONTWERP VAN WET (2)") inside the file one bookmark opens: the headings are right. In one the opinion is headed "RAAD VAN STATE AFDELING WETGEVING / ADVIES 79.182/2-3" and is not read. In one the bill's words over the columns of a concordance table open four more bills.

## What Changes
- `sections-0.5`: that heading opens the opinion; once the bill is marked, its words inside a coordination part open no bill, unless numbered or followed by the King's name.
- `parts-rules-0.2`: a heading that numbers the next part of its kind, in the file a bookmark of that kind opens, is no difference; the row names it.

## Impact
- Specs: article-discussion, extraction-cross-check. Code: `legislation/sections.py`, `crosscheck/parts.py`, `crosscheck/rules/parts.py`. No migration.
- `read_discussion 56` reads every main document again, then `cross_check 56 --check document-parts`.
