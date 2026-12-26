## 1. Tests first

- [x] 1.1 `tests/test_crosscheck_conflict.py`: `Outcome` refuses a conflict without two printed values from different sources (and the other conditions), an unanswered row without a reason class, a reason class on another verdict
- [x] 1.2 The run refuses a reason class its check does not list; a refused outcome is a failed unit with nothing stored
- [x] 1.3 Every unanswered row of the fixtures carries the reason class of its branch; the signatory comparison gives one per branch
- [x] 1.4 A bump of one check's `RULES` computes that check again and no other
- [x] 1.5 The totals print the sources that differ and each reason class; the page lists a conflict row with both printed values, on the list of a check and on the view of one dossier; the sitting page words a conflict

## 2. Rules files and the shared outcome

- [x] 2.1 `crosscheck/outcome.py` with `Outcome` and its refusals, `method`, `load_copy`, `Unit`, `unit_key`, `digest`
- [x] 2.2 `crosscheck/rules/{bounds,text,facts,page,counts,sheets,parts,signatories}.py`: units, verdict rules, tolerances, `RULES`, `REASONS`; `runner.py` keeps the loop and the totals
- [x] 2.3 `sittings.py`: `RULES`, `REASONS`, reason classes, conflict in the totals
- [x] 2.4 `signatories.compare` gives the reason class of each branch that does not compare

## 3. Verdict, migration and display

- [x] 3.1 `conflict` in `CrossCheck.VERDICTS` and `SittingCheck.VERDICTS`, migration `0005_sources_differ`
- [x] 3.2 Command totals; `about.py` texts; `reader/checks.py`, `checks.html`, `sitting.html`, the dossier line
- [x] 3.3 `cross_checks.csv` and the JSON working copy carry the reason class and the printed values

## 4. Verify and document

- [x] 4.1 Full test suite, `makemigrations --check`, `openspec validate add-sources-differ-verdict`
- [x] 4.2 On the work copy: migrate, `cross_check 56`, the totals equal those before, every row compared with the row stored before for the same inputs
- [x] 4.3 README "Verified" and layout, `docs/DEVELOPMENT-PLAN.md` 7.1, `docs/API.md`, `docs/DEPLOYMENT.md`
