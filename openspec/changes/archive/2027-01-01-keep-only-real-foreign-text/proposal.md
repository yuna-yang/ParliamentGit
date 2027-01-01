# Keep only text that is really in the other language

## Why
An independent review of the step that gives a column its language (PDF-18) found blocks left in the wrong language: a
French heading with a Dutch name ("N° 6 de M. Van Quickenborne", 56K0369003 p. 6), a Dutch instruction that quotes French
(56K0459003 p. 4). It also found three pages that the check by words called wrong and that are right.

## What Changes
- A block keeps another language than its column's only where its own running words tell it, not names or quotations.
- The check by words judges a column without what both columns print as soon as the rest holds a word of its language.

## Impact
`legislation/pdftext.py` (`pdftext-0.10`), `crosscheck/rules/text.py` (`text-rules-0.4`), README. On `pdf-series-2`.
