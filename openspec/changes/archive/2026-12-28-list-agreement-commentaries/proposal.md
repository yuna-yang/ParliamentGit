# Show a commentary on an agreement's articles beside no change

## Why
A bill that approves an agreement can print a commentary on the agreement's articles (56K1000001 p6, "TOELICHTING BIJ
DE ARTIKELEN VAN HET SAMENWERKINGSAKKOORD"). The commentary took the bill's numbering whenever the document printed one
commentary and one bill, so the agreement's "Art. 2" could be shown beside the bill's article 2. On a copy of the local
database of 2026-12-28, 11 of the 591 commentaries that had the bill's numbering are about an agreement's articles; nine
of them hold passages.

## What Changes
- A commentary whose heading names an agreement and no bill is listed only.
- So is a commentary of a bill whose cover says it approves an agreement, headed in general words, that prints an article
  number beyond the bill's own last article (counted up to the line the bill is given on).
- basis-0.3; stored texts are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/discussion.py`. No model change, no migration, no new request.
- Not covered: a generally headed commentary on an agreement whose articles read stay within the bill's own count; a part
  that holds the commentary on an agreement and then the one on the bill is listed only as a whole (56K1618001); the
  eleventh commentary (56K1486001) prints headings with a colon that are not read, so it holds no passage and its part
  keeps the numbering `document`.
