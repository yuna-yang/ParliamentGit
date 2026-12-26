## 1. Tests first

- [x] 1.1 `tests/test_votes_counter.py`: the check imports nothing from the reader and contains none of its patterns; COUNTER is vote-count-0.2
- [x] 1.2 Normal form, markers in either order and spacing, annex headings in any order with any dash and a status; lines that are neither
- [x] 1.3 Occurrences and carried markers (s117, s127), the quorum form (s48, s49), a French-first count heading ending a list of names (s12), an annulled vote that is no gap and a missing number that is (s60), signs of a vote with no marker and a count printed without a number (s117, s129)
- [x] 1.4 The sitting check per vote on built reports: occurrences, annex line, unstored count, annulled vote, gap; the standard sitting agrees

## 2. Implementation

- [x] 2.1 `crosscheck/votes.py`: normalised recogniser, occurrences, carried, forms, status, gaps, signs; same return keys as before plus the new ones
- [x] 2.2 `crosscheck/sittings.py`: question counts and annex flag per stored vote; per-vote comparison and gap in vote-numbers
- [x] 2.3 `crosscheck/about.py`: methods, shares and agreement texts of vote-numbers; existing test wording updated

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-vote-counter-independent`; `makemigrations --check --dry-run`
- [x] 3.2 `cross_check 56 --check vote-numbers --check vote-totals` on the work copy before and after; every new disagreement diagnosed
- [x] 3.3 README "Verified" entry with the numbers, DEVELOPMENT-PLAN 7.1 row
