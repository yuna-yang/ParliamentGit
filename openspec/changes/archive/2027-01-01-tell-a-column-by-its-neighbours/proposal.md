# Tell the language of a column by the pages beside it

## Why
A column takes one language when at least 80 % of its confidently read text is in it. A French column that quotes Dutch
articles at length (56K1930001 p. 146), or a column of article numbers, tells none: its article headings were stored
without a language and count in both versions. And a column that is mostly a quotation took the language of the quotation, so
that French paragraphs were stored as Dutch (56K0913001 p. 68).

## What Changes
- Where a column does not tell its language, the other column of the page and the nearest pages on both sides whose two
  columns are told by their own text give it, when they agree and the page's own words bear it out.
- A column told in the language of its quotation is corrected where it also holds text of the language that the pages on
  both sides give it.
- No side of the page is taken to be of one language, and a text with one language in both columns keeps it.

- The check of the stored text leaves a quotation printed in both columns out when it judges the language of a column.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`) and `crosscheck/rules/text.py` (`text-rules-0.4`), on the branch `pdf-series-2`.
