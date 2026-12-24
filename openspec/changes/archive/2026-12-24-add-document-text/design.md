## Context

A spike on the five PDFs of dossier 55K3719 showed: all have a text layer; the gutter between the French and Dutch columns sits near x = 290–306 pt on most pages, but document 001 page 3 has three columns (French, Dutch, German) with 12 pt gutters, and signature blocks and headings are centred across the gutters.

## Decisions

1. **pdfplumber, not PyMuPDF.** PyMuPDF is AGPL and would bind the whole project; pdfplumber is MIT and gives word boxes, which is all that is needed.
2. **Bands first, then gutters.** A page is cut into bands at vertical gaps larger than 1.45 times the line pitch; inside a band a gutter is a strip at least 8 pt wide that no line crosses. If a band of four or more lines has no clean gutter, up to a quarter of its lines may cross (they become full-width lines and split the band). Fixed half-page splitting was rejected: it would cut centred lines and fail on three columns.
3. **The column decides the language.** Function-word counting per block is unreliable for short blocks ("N° 1 de M. Van Quickenborne" reads as Dutch). When at least 80 % of the confidently read text at one column position of a page is one language, all blocks there take it. A block that still cannot be told is "und", never a guess.
4. **Anchors are per PDF snapshot** (`p<page>-<n>`). A new snapshot of the same PDF, or a new extractor version, may renumber them; statements therefore also store the quoted words (later items).
5. **Extraction replaces** the stored text of a document on every import (same bytes and extractor give the same blocks).
6. **Limits kept visible:** line-end hyphens are kept (`iden-tique`); drop capitals on cover pages come out as fragments; no OCR.

## Risks / Trade-offs

- Thresholds were tuned on one dossier's five PDFs and two test layouts → `[[expect.text]]` lets an editor pin passages per case so that a wrong column assignment fails the case check.
- A justified single line standing alone could be split into false columns → not seen in the five PDFs; would show as "und" fragments.
