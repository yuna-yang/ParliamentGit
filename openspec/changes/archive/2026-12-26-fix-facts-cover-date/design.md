## Context

`crosscheck/rules/facts.py` holds the verdict of the check "document-facts"; `crosscheck/facts.py` reads the cover.
The outcome "the sources differ" (PREP-1, `crosscheck/outcome.py`) needs two printed values from different printed
sources ("dossier page", "cover of the PDF"), each with two readings that give it. The rule there is not weakened.

## Decisions

1. **The window.** Lower edge: filing date minus 21 days (`COVER_BEFORE_FILING`). Upper edge: the later of the filing
   date and the distribution date, so that a cover equal to the filing date always agrees, also on a page that prints
   a distribution date before the filing date (six rows of legislature 56) or none. The 21 days are the owner's
   default; measured on the work copy, the covers dated before filing lie 1, 2, 5, 10 and 18 days before it, and the
   next one 89 days, so every window from 18 to 88 days gives the same verdicts.
2. **Agree, not tolerance.** A cover inside the window is a different fact that matches, not a measurement within a
   margin: the row agrees and `detail.cover_matches` names the relation.
3. **Second reading of the dossier page.** Only for a row outside the window. The stored page is loaded through
   `outcome.load_copy` and decoded as Latin-1 (dates and codes are ASCII; no encoding is detected and nothing is
   imported from `sources.fiche`). The document's part runs from the first occurrence of its code to the next other
   document code. Its tags are dropped, and the dates are taken after the printed labels "Indieningsdatum" and "Datum
   ronddeling", or, for a sub-document, the first date before "Datum ronddeling". A date elsewhere on the page
   confirms nothing. When the search does not give the stored dates, the row disagrees.
4. **The cover's two readings** are the Dutch and the French date; they must be the same date, else the row disagrees.
   A cover with one language read cannot be "the sources differ".
5. **Replacement covers.** The marker is matched as a whole phrase with spacing folded. It changes the words and the
   page value shown (the latest date the page prints), not the window: on legislature 56 one of about 80 marked covers
   lies outside it (56K0500001, dated two days after distribution).
6. **Printed values** are strings, as the page shows them: "filing date 2028-12-18, distribution date 2025-12-19".

## Risks

- The upper edge admits a cover equal to the distribution date when the page's filing date is mistyped years earlier
  (six rows diagnosed as page typos). Those rows agree under the default; the report names them for the owner.
