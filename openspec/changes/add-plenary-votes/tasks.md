# Tasks

## 1. Model and parser

- [ ] 1.1 Models `Sitting`, `RollCall`, `Ballot`, `Member` with migration and uniqueness (sitting, vote number). Verify: model tests.
- [ ] 1.2 Plenary report parser (pure) for NL and FR markers. Verify: tests on a synthetic report and on the saved real 55 / ip304 report (votes 071, 072).

## 2. Checks and identity

- [ ] 2.1 Totals checker producing review items. Verify: tests for matching, mismatching and zero counts (0 + 99 + 27 = 126; 70 + 23 + 29 = 122).
- [ ] 2.2 Roster loader and exact-match resolver with unresolved and ambiguous states. Verify: duplicate-surname test.

## 3. Import and reader

- [ ] 3.1 Manifest source kind `plenary-report`; import reuses snapshots and atomic upsert. Verify: re-import idempotence test.
- [ ] 3.2 Reader shows listed author, amendment ballot, whole-proposal ballot as separate facts; withdrawal as event. Verify: view test for the case A sponsor; no stance wording test.
- [ ] 3.3 Docs and `check_case` expectations updated; `openspec validate add-plenary-votes`.
