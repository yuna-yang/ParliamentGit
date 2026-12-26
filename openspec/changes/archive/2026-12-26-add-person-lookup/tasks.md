## 1. Register and roster

- [x] 1.1 Reader of the data service's answers (`people/register.py`), refusing any other layout, reading names, numbers, dates and labels only
- [x] 1.2 `read_register` with snapshots of every answer, a request limit checked before the bodies are asked for, data.dekamer.be on the allowlist and paced with the Chamber's site
- [x] 1.3 `build_roster`: persons from the plenary assembly and the member keys of author lines, joined by full name only

## 2. Matching

- [x] 2.1 `people/names.py`: the rules, the government rule, candidates for ambiguous and near names
- [x] 2.2 `match_names` for signature lines and heading names, stored per printed text with reason, method and origin
- [x] 2.3 The names under the stored votes matched by the same run (place "ballot")
- [x] 2.4 The command prints distinct texts, times printed and shares per place and outcome

## 3. Cross-check

- [x] 3.1 `crosscheck/signatories.py` and the `sheet-signatories` units in the runner, with what each method shares
- [x] 3.2 The check on `/checks/<legislature>/` and in `cross_checks.csv`

## 4. Pages

- [x] 4.1 Amendments page: matched names link to the person's page, others shown with the reason
- [x] 4.2 Member page: signatures, ballots, how complete the reading is, party texts with where and when, register lines with the test-data notice, register-only persons
- [x] 4.3 Sitting and votes pages link a matched name under a vote
- [x] 4.4 Members page publishes the rates

## 5. Data

- [x] 5.1 Amendments and ballots files: key, outcome and reason per printed name; `roster.csv` and `register_lines.csv`
- [x] 5.2 JSON lists of amendments and ballots carry the outcome
- [x] 5.3 docs/API.md, README (privacy, status, Verified), LICENSE-DATA.md, docs/DEVELOPMENT-PLAN.md row 26, docs/DEPLOYMENT.md

## 6. Verification

- [x] 6.1 Tests offline with built answers of the service (`tests/register_builder.py`), including the privacy guard on the fields
- [x] 6.2 Run on the local copy: `migrate`, `match_names 56`, `cross_check 56 --check sheet-signatories`, the pages and files through the test client; the ballots of the 15 trial sittings measured read-only from the trial copy
