## Why

The check "document-facts" compared the date printed on a document's cover with the filing date of the dossier page and
called every difference a disagreement. On the work copy of legislature 56 that gave 57 disagreements out of 4,103
rows, and none of them is a reading error: the number never differs, the Dutch and French covers print the same date
in every row, and the dossier page prints the stored dates (fix plan item FCT-1; diagnosed patterns fct:F1 to F4).
The cover prints the document's own date (the day it was dated, signed or printed), which is a different fact from the
day the Chamber registered it: it is often the distribution date (fct:F1) or a few days before filing (fct:F2). The
remaining rows are the Chamber printing two dates that cannot both be the document's (a mistyped year or month,
fct:F3; a cover dated by the event a report covers or by a reissue, fct:F4).

## What Changes

- The cover date is compared with the dossier page as a fact of its own (owner's default, decision Q12): it matches
  when it lies from 21 days before the filing date up to the later of the filing and distribution dates. The row then
  agrees and its detail names which date the cover matches (the filing date, the distribution date, between the two,
  or so many days before filing).
- Outside that window the row is "the sources differ" (`conflict`), with the dossier page's dates and the cover's date
  as the two printed values, provided the Dutch and French covers print the same date and a plain text search of the
  stored dossier page (not the fiche parser) finds the page's dates in the document's own part of the page. Otherwise
  the row disagrees. Nothing is corrected.
- The cover reader (`facts.COVER` pdf-cover-0.2) also reads the marker "TER VERVANGING VAN HET VROEGER RONDGEDEELDE
  STUK" / "EN REMPLACEMENT DU DOCUMENT DISTRIBUÉ PRÉCÉDEMMENT"; a replacement is compared with the latest date the page
  prints for it, and the row says it is a replacement.
- New method version `facts.PAGE_SEARCH` page-search-0.1; rules `facts-rules-0.2`; the distribution date joins the
  unit's inputs.
- `crosscheck/about.py` (the document-facts entry only), the spec, README, DEVELOPMENT-PLAN 7.1 follow.

Not in this change: the page-rules check (one source, unchanged), the fiche parser, the PDF reader.

## Impact

- Code: `crosscheck/facts.py`, `crosscheck/rules/facts.py`, `crosscheck/about.py` (text), `reader/checks.py` (one label list), tests.
- Rebuild: `cross_check 56 --check document-facts` (every row of the check is computed again once).
