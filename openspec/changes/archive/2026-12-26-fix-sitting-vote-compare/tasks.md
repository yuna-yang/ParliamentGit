## 1. Tests first

- [x] 1.1 `tests/test_sittings_compare.py`, the second reading: printed total, green lights, members who took part and quorum not reached (not a majority not reached, not "bereikt"), names not available, no annex only with the sentence and no heading
- [x] 1.2 The sitting checks on built reports: standard sitting, no annex (s81), annulled vote (s60) and the digest on its status, quorum not reached (s110), green lights and a count printed only in the annex (s92, s49), counts conflict (s135), several conflicts in one row (s102, s159), names not printed (s140), a difference beside a conflict, a reader conflict the check does not find, only annulled votes, the command totals and the sitting page
- [x] 1.3 Interim expectations of earlier items updated: `tests/test_vote_pages.py` (sitting 81), `tests/test_crosscheck_conflict.py` (RULES), `tests/test_votes_counter.py` (COUNTER, green lights)

## 2. Implementation

- [x] 2.1 `crosscheck/votes.py` (vote-count-0.3): total, green lights, took part, no quorum, names not available, no annex, lines of markers and headings
- [x] 2.2 `crosscheck/sittings.py` (sittings-rules-0.2): stored fields in `_units` and the digest; vote-numbers with annulled votes and no annex; vote-totals place by place, conflicts derived and compared with the reader's, two printed values; reason class only-annulled
- [x] 2.3 `crosscheck/about.py`: methods, shares and agreement of both sitting checks

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-sitting-vote-compare`; `makemigrations --check --dry-run`
- [x] 3.2 `cross_check 56 --check vote-numbers --check vote-totals` on the work copy; every remaining row listed
- [x] 3.3 README "Verified" entry and status, DEVELOPMENT-PLAN 7.1 row, DEPLOYMENT note
