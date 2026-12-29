# End an opinion's passages at its sub-headings and signatures, and say when its numbers are an agreement's

## Why
Two older faults of the passages read from opinions of the Council of State, exposed once false headings of a
preliminary draft stopped cutting the opinion short (sections-0.4).

1. A passage ran past the Council's sub-headings, the signature block and the footnotes after it (56K0288001 p49-50,
   56K0768001 p26-27).
2. In bills of assent, article headings of an opinion can be those of the agreement (56K1822001 p25-35, under "Tekst
   van het samenwerkingsakkoord"), while the stored note said an opinion's numbers are those of the preliminary draft.

Opinion passages are listed on the Discussion page only, so no comparison was wrong.

## What Changes
- In an opinion only, a passage also ends at a sub-heading of the Council, a signature title and a closing asterisk (told from a footnote mark by its height).
- An opinion with article headings under its examination of an agreement is stored as "numbering not established",
  with the count of those passages.
- passages-0.5 and basis-0.4. Stored texts are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/passages.py`, `legislation/discussion.py`. No model change, no
  migration, no new request.
- Measured on a copy of the database: 320 of 2,398 opinion passages (139 documents) end earlier, 10 opinions become
  "not established"; no other stored value differs.
- Not covered: a footnote at the foot of a page before the end of a passage stays inside it, and one printed behind the
  line that ends a passage is left out of it (a passage is one run of stored blocks); the numbering is stored per part,
  so an opinion with both kinds of heading is unsettled as a whole; article headings the heading reader does not
  recognise still let the article before run on.
