# Read the committee votes the report reader still misses

## Why
After change read-reports-in-full, 469 of the 501 stored reports of legislature 56 were read in full, and its documents
list votes still missed: sentences cut by the end of a block, words mistyped or letter-spaced, withdrawals said inside
another sentence, decisions in the active voice, one report read as "none" and one read in part.

## What Changes
- A vote sentence left open at the end of a block is read on in the next blocks of its language.
- Letter-spaced result words, and a printed count whose participle is missing, are read.
- Numbered withdrawals said in other words, the committee's active-voice decisions on requests, and further requests are
  read. Report approvals, other bodies, reported speech, wishes, questions and futures stay out.
- Article-by-article replies printed under a lettered subdivision of the general discussion are read as discussion.
- Reader version reports-0.4; stored reports are read again from their stored text, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/reports.py`. No model change, no migration, no new request.
