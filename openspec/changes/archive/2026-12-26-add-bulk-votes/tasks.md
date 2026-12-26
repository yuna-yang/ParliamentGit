## 1. Trial and reader

- [x] 1.1 Fetch the list of sittings and 15 reports of legislature 56 through the bounded fetcher (16 requests; one more for the list with `--list-only`)
- [x] 1.2 Measure the first reader on them and record why it fails
- [x] 1.3 `proceedings/votereader.py` (`vote-reader-0.1`): state machine over the printed markers, closed failure kinds
- [x] 1.4 Fixtures for each layout found in the trial (`tests/vote_fixtures.py`), tests in `tests/test_votereader.py`
- [x] 1.5 Check the two reports of legislature 55 read the same as with the first reader
- [x] 1.6 `proceedings/sittinglist.py`: the list of sittings, refused whole on a row it cannot read

## 2. Storage and command

- [x] 2.1 `RollCall` origin, reader version, form, not_read, remarks, group totals; `VoteQuestion`, `VoteReference`, `ListedSitting`; snapshot kind "plenary-list"; migrations
- [x] 2.2 `proceedings/bulkvotes.py`: plan, run, archive first, status change, limit, stop rules, curated check, one sitting per transaction
- [x] 2.3 Command `import_votes` with `--dry-run`, `--from`, `--to`, `--limit`, `--refetch`, `--list-only`, `--archive-only`, log and exit status
- [x] 2.4 An editor's import takes over a sitting read in bulk
- [x] 2.5 Tests in `tests/test_bulkvotes.py`

## 3. Pages

- [x] 3.1 Votes page of a dossier: votes read in bulk, software notice, list of what was not read
- [x] 3.2 List of sittings and page of a sitting
- [x] 3.3 Coverage figures on the overview and in `coverage`
- [x] 3.4 Comparison page: link to the votes, stated as no cause
- [x] 3.5 Tests in `tests/test_vote_pages.py`

## 4. Data and cross-check

- [x] 4.1 `/downloads/votes.csv`; ballots file covers bulk ballots; three JSON lists; `docs/API.md`
- [x] 4.2 `crosscheck/votes.py`, `SittingCheck`, `cross_check` runs the two sitting checks; sitting page and checks page show them
- [x] 4.3 Change event "vote stored": not done (see design, decision 11)

## 5. Documentation and checks

- [x] 5.1 README (status, verified entry with the trial figures, layout), `docs/DEVELOPMENT-PLAN.md` row 25
- [x] 5.2 Full test suite, `openspec validate`, `makemigrations --check --dry-run`
- [x] 5.3 Read the 15 trial reports into the local database copy, run the cross-check, open the pages, measure times
- [x] 5.4 `docs/DEPLOYMENT.md`: not edited (open on another branch); reported
- [x] 5.5 Full fetch of legislature 56 (about 159 requests): not part of this change; left to the owner after merge, the commands are in the README entry and the hand-over
