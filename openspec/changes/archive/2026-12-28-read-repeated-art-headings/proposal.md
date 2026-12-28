# Read the heading forms with a repeated "art." and a "1er" behind the slash

## Why
Headings of the Chamber's documents that the passage reader does not read leave what is printed under them filed under
the article before it: a list or range that repeats the word ("Art. 4 (nouveau) à art. 6 (nouveau)", "Art. 26
(vroeger art. 18) en art. 27 (nieuw)", "Art. 1er/1 et art. 1er/2 (nouveaux)", 56K1285003 p14) and a number with "er"
behind its slash ("Art. 121/1er (nouveau)", 56K1342010 pp25, 27). All stand in documents the passage readers read.

## What Changes
- A list or range in a heading may repeat "art.", "artikel" or "article" behind the joiner.
- "er" behind the number after a slash belongs to the number and is dropped from its key.
- In committee reports, a heading broken inside its note on the earlier number ("... en art. 127 (vroeger" / "art. 101)") is read over its
  two lines.
- Versions passages-0.3 and reports-0.6; stored texts are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/passages.py`. No model change, no migration, no new request.
