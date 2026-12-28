## 1. Tests first

- [ ] 1.1 `tests/pdf_builder.py`: a helper for a span with declared text; `/Properties` for pages and forms.
- [ ] 1.2 `tests/test_pdftext_actualtext.py`: the scenarios of the spec and the regression cases ("financiële",
      "beëindiging", "coördinatiecel"); see them fail.

## 2. Reader

- [ ] 2.1 `legislation/pdftext.py`: collect marked content with declared text, apply, refuse and log; `pdftext-0.7`.
- [ ] 2.2 All tests pass.

## 3. Real files

- [ ] 3.1 The four regression cases read from the archive, before and after.
- [ ] 3.2 The 31 regression dossiers on two fresh copies of the work database, same commands, only the reader differs;
      verdicts, downstream figures, changed blocks (also a seeded sample of 300 other documents).

## 4. Docs

- [ ] 4.1 README "Verified" entry and status, plan section 7.1, DEPLOYMENT.md if an operation changes.
- [ ] 4.2 `openspec validate`, archive.
