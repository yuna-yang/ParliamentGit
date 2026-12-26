## 1. Tests first

- [x] 1.1 `tests/test_votereader_grammar.py`: the reader imports nothing from the cross-check; READER_VERSION vote-reader-0.3
- [x] 1.2 Markers in either order and spacing, count markers, non-markers; s117 (15 questions, 14 carried), s60 v138, s127 v1
- [x] 1.3 Electronic counts: s96 marker form, s48 to s50 quorum section after "no annex", count marker with a named block, French-first and dash variants (s12, s22), form from the annex (s92)
- [x] 1.4 Carried over only after the question (s110); a refused carry keeps the flag
- [x] 1.5 Annex headings in either order; annulled vote (s60 v43, body only, annex only, marked as taken); unknown status; a list stops at an unknown heading
- [x] 1.6 Stored and shown: status in the database, no ballots, the sitting page, the coverage figure, the import report

## 2. Implementation

- [x] 2.1 `proceedings/votereader.py`: grammar, body form, status, annex start, carried-over flag; vote-reader-0.3
- [x] 2.2 `proceedings/models.py` `RollCall.status` and migration 0003; `bulkvotes.store_sitting`, `VoteReport.votes_annulled`, `import_votes` output
- [x] 2.3 `reader/sittings.py`, `sitting.html`: annulled votes apart; `releases/datasets.py` and `releases/lists.py`: `status`; `docs/API.md`
- [x] 2.4 Existing tests: version strings, the coverage figure, the VOT-1 check tests simulate the old misses

## 3. Verification and docs

- [x] 3.1 Full test suite; `openspec validate fix-votereader-marker-grammar`; `makemigrations --check --dry-run`
- [x] 3.2 Census of the reader over the 158 stored reports before and after; only the diagnosed sittings change
- [x] 3.3 On the work copy: `migrate`, `import_votes 56 --archive-only`, `match_names 56`, `cross_check 56 --check vote-numbers --check vote-totals`; remaining rows explained
- [x] 3.4 README "Verified" entry and status, DEVELOPMENT-PLAN 7.1 row, DEPLOYMENT
