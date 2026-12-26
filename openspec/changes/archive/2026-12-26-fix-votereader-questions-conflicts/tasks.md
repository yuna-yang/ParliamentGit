## 1. Tests first

- [x] 1.1 `tests/test_votereader_questions.py`: version vote-reader-0.4; carry-over kinds ("de vorige", "een vorige", a number, mixed languages); a carry-over problem marks only the question (s102 v37)
- [x] 1.2 Counts in prose: green lights (s48, s92), no figure in the body (s49, s50); quorum not reached (s110, s155 v2) with conflicts on the figure
- [x] 1.3 Explanation of vote keeps the question (s72, s95, s97); withdrawal and a decision by sitting and standing still orphan it
- [x] 1.4 Conflicts: body against annex (s135 v10), of a count, a misprinted total (s159 v20), the two languages' references (s146 v26); "verslag nr. 519/1"
- [x] 1.5 Names not printed: no annex (s81), technical reasons (s140 v4), the file ends after a count (s145 v8); a short list in the middle stays a refusal
- [x] 1.6 Stored and shown: the new fields, ballots, totals_agree, the sitting page, the Votes page, coverage, the CSV and the JSON
- [x] 1.7 Existing tests changed on purpose (named in the proposal)

## 2. Implementation

- [x] 2.1 `proceedings/votereader.py` vote-reader-0.4
- [x] 2.2 `proceedings/models.py` and migration 0004; `bulkvotes.store_sitting`, `VoteReport`, `import_votes` output
- [x] 2.3 `reader/sittings.py`, templates (sitting, votes, counts, question, member); `releases/datasets.py`, `releases/lists.py`; `docs/API.md`

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-votereader-questions-conflicts`; `makemigrations --check --dry-run`
- [x] 3.2 The reader over the 158 stored reports before and after, vote by vote: only the diagnosed votes change
- [x] 3.3 On the work copy: `migrate`, `import_votes 56 --archive-only`, `match_names 56`, `cross_check 56 --check vote-numbers --check vote-totals`; every remaining row with its cause
- [x] 3.4 README "Verified" entry and status, DEVELOPMENT-PLAN 7.1 row, DEPLOYMENT
