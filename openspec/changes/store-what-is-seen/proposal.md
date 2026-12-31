# Store what is seen on the page

## Why
A PDF can hold letters nobody sees: a footer left under a white box, words in the colour of their ground, a second
language under a pasted page. Both ways judged only some of these, each by its own approximation, so they disagreed on
letters and stored text such as "KAMER 34e ZITTING", two footers mixed.

## What Changes
- One definition for both ways: a letter is stored when a reader of the printed page sees it.
- The stored text keeps the shapes and images of a page in the order they are painted. A letter under a later opaque one
  is left out, and so is a letter without opacity or in the colour of its ground. An image hides nothing: programs that
  remove transparency redraw pieces of words as images over the letters.
- The second reader (PDFium) hides each text object that may not be seen, together with its repeats, draws the page again,
  and leaves a letter out when too little of its box changes.

## Impact
`legislation/pdftext.py`, new `legislation/pdfpaint.py`, `crosscheck/pdfwords.py`; `pdftext-0.10`, `pdfium-text-0.3`, on the
branch `pdf-series-2`. One pull request for both ways: either alone makes them disagree more.
