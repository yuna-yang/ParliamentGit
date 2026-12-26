## 1. Methods (pure, no database)

- [x] 1.1 Search for the method and its limits (N-version checking; licences of PDF readers) and record what was rejected
- [x] 1.2 `crosscheck/bounds.py`: run of numbered articles, wording shared with another document, bookmarks of the PDF
- [x] 1.3 `crosscheck/pdfwords.py`: second reading with PDFium and the comparison per page (`uv add pypdfium2`)
- [x] 1.4 `crosscheck/facts.py`: number and date on the first page, number in the file's properties, five rules of a dossier page
- [x] 1.5 `crosscheck/counts.py`: pairing without order
- [x] 1.6 `crosscheck/sheets.py`: amendment headings counted per language in the second reading

## 2. Storage and command

- [x] 2.1 `CrossCheck` with migration `crosscheck.0001`
- [x] 2.2 `crosscheck/runner.py`: units, inputs and digests per check, verdicts and tolerances, summaries
- [x] 2.3 Command `cross_check <legislature> [--check NAME] [--dossier CODE]`: offline, resumable, idempotent, error exit

## 3. Pages and data

- [x] 3.1 `/checks/<legislature>/` with counts, rows, answers side by side, links, the methods and what they share
- [x] 3.2 The line on the comparison page and the dossier overview; link from the overview of a legislature
- [x] 3.3 `/downloads/cross_checks.csv`, `cross_checks` in the working-copy JSON, `docs/API.md`

## 4. Real run and reading of the disagreements

- [x] 4.1 Run for legislature 56 on the database copy; time it; totals per check
- [x] 4.2 Open the largest start-and-end disagreements in the stored text and say which method is right; refine the second ways where they were wrong (never the first ways)
- [x] 4.3 Write the list for the owner (git-ignored `private/`), with 56K1550 and 56K1754
- [x] 4.4 Record the error classes found in first ways, with counts, as follow-ups (not fixed here)

## 5. Tests and documents

- [x] 5.1 `tests/crosscheck_builder.py` (a government bill with the chapter heading three times, an adopted text, an amendment sheet; bookmarks and keywords in `tests/pdf_builder.py`) and `tests/test_crosscheck.py`, with fixtures on which the ways must disagree
- [x] 5.2 README (status, layout, verified entry with the measured rates and their caveats), `docs/DEVELOPMENT-PLAN.md` (app, row 29)
- [ ] 5.3 `docs/DEPLOYMENT.md`: not done (not to be edited in this work item; the command is to be added there, and after the refresh in the service file, as a follow-up)
- [ ] 5.4 Second reading of the dossier page from its French version: not done (needs one request per dossier; no request was allowed in this work item)
