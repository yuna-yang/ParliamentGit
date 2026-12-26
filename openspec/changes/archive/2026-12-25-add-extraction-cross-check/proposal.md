## Why

Everything the site shows about a bill read in bulk was located and extracted by one program per step: one reader of the PDF, one finder of where the text of a bill starts and ends, one parser of the dossier page, one count of changed paragraphs, one reader of amendment sheets. Nothing but a small human sample says whether a step was right, and the owner found by reading that the finder had placed the text of 56K1550 in the wrong part of the document (the heading "HOOFDSTUK 1" is printed three times and the bill is the last). The owner asked for each step to be done a second and a third way by program, compared, and for the disagreements to be listed for review.

## What Changes

- New app `crosscheck` with one table (`CrossCheck`): per dossier or document and per check, every method's name, version and answer (or the reason it gave none), what the method shares with the others, a verdict (all agree / within the stated tolerance / disagree / not comparable), a one-sentence summary, the size of the difference and when the row was made.
- Six checks, each with the first way and one to three other ways written without the first way's functions or rules:
  - **where a version starts and ends**: the headings and closing lines (first way); the last run of articles numbered from 1 that a dating line closes; the run of paragraphs whose wording another document of the dossier also prints; for government bills, the bookmark the Chamber's typesetting leaves on the bill's part of the PDF;
  - **text of the PDF**: the stored text (pdfplumber) against a second reading of the stored file with PDFium (new dependency `pypdfium2`, Apache-2.0 or BSD-3-Clause);
  - **number and date of a document**: the dossier page against the first page of the PDF and against the file's properties;
  - **rules a dossier page must satisfy** (one source, said so): numbering without a gap, no document filed before submission, none distributed before it was filed, an adopted dossier lists an adopted text, no law published before its date;
  - **counts of changed paragraphs**: pairing in reading order against pairing without order;
  - **amendments on a sheet**: the reader's amendments against the Dutch and the French headings counted in a second reading of the PDF.
- Command `manage.py cross_check <legislature> [--check NAME] [--dossier CODE]`: offline (stored rows and stored copies only), resumable, idempotent, error exit when it could not run.
- Page `/checks/<legislature>/`: counts per check and verdict, the disagreements first, each row with the answers side by side and links to the dossier, the text on the site, the comparison and the official PDF.
- One line on the comparison page and on the dossier overview: "document 001: 4 program methods agree within 6 blocks" or "the 3 program methods disagree: see the check", beside the existing notice that no editor checked the versions.
- Data: `/downloads/cross_checks.csv` and a `cross_checks` list in the working-copy JSON of a dossier.
- Wording everywhere: methods agree; nothing is "verified".

Not in this change: fixing anything a second way reveals in a first way (the findings are recorded with counts and proposed as follow-ups); running the checks inside the scheduled refresh; a second reading of the dossier page from its French version (those pages are not stored and would need one request per dossier); a second PDF reader built on the same engine as the first (pdfminer.six) or under a licence the project cannot take (PyMuPDF, AGPL); any language model.

## Capabilities

### New Capabilities

- `extraction-cross-check`: the checks, their methods and what they share, the verdicts and tolerances, the command, the page.

### Modified Capabilities

- `text-compare`: the comparison page says what the other program methods found.
- `dossier-reader`: the dossier overview says the same.
- `change-overview`: the overview of a legislature links to its cross-checks.
- `data-downloads`: a file of cross-checks.
- `releases-api`: the working copy carries the cross-checks; a release does not.

## Impact

- Code: new `crosscheck/` (models, migration 0001, `bounds.py`, `pdfwords.py`, `facts.py`, `counts.py`, `sheets.py`, `runner.py`, `about.py`, the command), `reader/checks.py`, two templates, small additions to `reader/views.py`, `reader/urls.py`, three templates, `site.css`, `releases/datasets.py`, `releases/export.py`, `releases/views.py`, `parliamentgit/settings.py`; `tests/crosscheck_builder.py`, `tests/test_crosscheck.py`, `tests/pdf_builder.py` (bookmarks and keywords).
- Dependency: `pypdfium2` (PDFium), already installed indirectly by pdfplumber, now named because the code imports it.
- Data: one new table. No fetched data is changed; no request is made. A whole run for legislature 56 takes about a quarter of an hour on the development machine and is run by the owner after merge and after each large import.
- Not changed: `legislation/stagefinder.py`, `legislation/pdftext.py`, `legislation/diffing.py`, `sources/fiche.py`, `sources/refresh.py`, `docs/DEPLOYMENT.md`.
