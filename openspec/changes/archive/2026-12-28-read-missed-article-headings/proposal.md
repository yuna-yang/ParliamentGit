# Read two heading forms the passage reader misses

## Why
Votes of committee reports stand under the wrong article (found while reading reports-0.4): a French heading that ends in
"(nouveaux)" is not read (56K1508005 pp7-8), and the line "Opschrift" / "Intitulé", which heads what is said of the
title of the text, ends no article passage (56K1368007 p22).

## What Changes
- A note "(nouveaux)" behind an article number is read like "(nouveau)".
- A title line ends the passage of its language; the report reader also reads vote sentences in stretches cut at it.
- Versions passages-0.2 and reports-0.5; stored texts are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/passages.py`, `legislation/reports.py`. No model change, no
  migration, no new request. The passage reader is shared with the commentary and opinion of main documents.
