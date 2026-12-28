# Read the article headings the passage reader still missed

## Why
What is printed under a heading the reader does not take stays filed under the article before it, or under none.
The forms that stand in documents the passage readers read: the points of an article taken by turns ("Art. 2, 1° en 2°",
"Art. 4, a)", "Art. 3.1°"; for instance 56K1244001, 56K1473001), a list of numbers over two lines (56K1754001,
56K1949001), a second number behind a slash ("Art. 17/2/1", 56K1536007), "Art" without its dot (56K1373002), a space
before the slash (56K0909010), and a note on the article of another act ("Art. 7 (artikel 197 van het koninklijk
besluit)", 56K1913001).

## What Changes
- Those forms are article headings. Points and letters name no article of their own.
- Left unread on purpose: "§" headings and "Artikel 1:" (in the documents met they number the articles of an agreement or
  of another act, which would then stand beside the bill's articles), and numbers that are corrupt in the stored text.
- Versions passages-0.4 and reports-0.7; stored texts are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/passages.py`. No model change, no migration, no new request.
