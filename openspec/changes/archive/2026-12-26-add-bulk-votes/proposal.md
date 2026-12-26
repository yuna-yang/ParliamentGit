## Why

The site stores a vote only for the three dossiers an editor keeps in a case file (3 roll calls, 374 ballots, all of legislature 55). For the 1,961 dossiers of legislature 56 read in bulk it stores none, so a reader sees that a bill's text changed and what was proposed and cannot see what the house decided. The reader of plenary reports was written against two reports of legislature 55. On a trial of 15 reports of legislature 56 fetched on 2026-12-26 it stopped on seven (a script the site appends after the last names; an electronic count without names, twice; a question that names the earlier vote by its number; no date found in the three newest, which start with a table of contents and use paragraph styles instead of headings) and read no list of names in another without saying so (the heading of the lists is printed with its languages the other way round). It read the names of 52 of the 340 votes.

## What Changes

- New command `manage.py import_votes <legislature>`: reads the Chamber's list of plenary sittings (one request), then for every sitting obtains the integral report through the bounded fetcher (archive first, size limit, one request per 5 seconds, one sitting per transaction, resumable, `--from`, `--to`, `--limit`, `--refetch`, `--list-only`, `--archive-only`, `--dry-run` with the request count and duration, a JSONL log) and reads every vote the report numbers. It ends with an error when a request failed, a report was refused or a vote was not read. Sittings read for a case file are not touched.
- New reader `vote-reader-0.1` (`proceedings/votereader.py`): a state machine over the markers the reports print, for both layouts of legislature 56 and the layout of legislature 55. For each vote: the number in the sitting, the counts printed at the vote and with the list of names, the names per answer, and for each question it settled (the vote itself, and every further question the house applied its result to) the question sentence and the agenda heading as printed in both languages, the sentence stating the result, and the anchor of the heading in the official file. An electronic count (supporters counted, no names printed) is stored as such. Counts per language group are stored where the report prints them (a special-majority vote).
- **Nothing is guessed.** A vote whose names do not add up to the printed count, whose two printed counts differ, whose names cannot be read, that has no list of names, or whose marker fits no rule is stored as *not read* with the reason and without ballots, and counted. A file that is not a report, or whose date is not the date the list prints, is refused whole.
- Votes read in bulk carry origin "software" and the reader version; those of case files stay "editor". A note the report prints about a member's vote ("(Mme X a voté comme son groupe.)") is stored and shown as printed and never applied to a ballot.
- A vote is linked to a dossier only by a document number the report prints in the question, or, when no question is printed, in the agenda heading, e.g. "(1550/8)"; the printed reference is stored as evidence. The kind (amendment, article, point, whole text, motion) is stored only when the printed line says it; otherwise "kind not stated". No link is made from dates or titles.
- Pages: the dossier's Votes page shows the votes read in bulk that print the dossier's number; a list of sittings and a page per sitting (`/sittings/<legislature>/`, `/sittings/<legislature>/<number>/`); the overview and `coverage` gain the counts; the comparison page links to the Votes page when a vote on the dossier is stored, and says that a vote is not the cause of a change.
- Data: `/downloads/votes.csv` (one row per question), the existing `/downloads/ballots.csv` now also holds the ballots read in bulk, and three paged JSON lists (votes of a legislature, ballots of one vote, votes that print a dossier's number).
- Cross-check: two checks per sitting by a second program method written apart (regular expressions over the text of the file, no paragraph model): the vote numbers, and the counts of each vote against the stored ballots. Stored in a table of their own (`SittingCheck`), made by `cross_check`, shown on the sitting page and counted on the checks page.

Not in this change: votes in committee; joining a printed name to a person or a political group (no group totals are printed in the 15 reports, so none are stored or shown); applying printed corrections; a change event "vote stored" (the event table is per dossier and per refresh run; see design); the full fetch of legislature 56 (about 159 requests, run by the owner after merge); feeds and search for votes.

## Capabilities

### New Capabilities

- `bulk-votes`: the command, the list of sittings, how a report is read and refused, what is stored as not read, how a vote is linked to a dossier, and the pages of sittings.

### Modified Capabilities

- `plenary-votes`: the Votes page of a dossier also shows votes read in bulk; an editor's import takes over a sitting that was read in bulk.
- `change-overview`: the coverage figures include sittings, votes, ballots and links.
- `text-compare`: the comparison page links to the votes that print the dossier's number.
- `data-downloads`: a file of votes; the ballots file covers bulk ballots.
- `releases-api`: three paged lists.
- `extraction-cross-check`: two checks per sitting.

## Impact

- Code: `proceedings/votereader.py`, `proceedings/sittinglist.py`, `proceedings/bulkvotes.py` and its command (new); `proceedings/models.py` with migration 0002; `proceedings/handlers.py` (take-over); `sources/models.py` (snapshot kind "plenary-list", migration 0007) and `sources/archive.py`; `reader/sittings.py` (new), `reader/views.py`, `reader/overview.py`, `reader/urls.py`, the `coverage` command, four templates; `releases/datasets.py`, `releases/lists.py`, `releases/urls.py`; `crosscheck/votes.py`, `crosscheck/sittings.py` (new), `crosscheck/models.py` with migration 0002, the `cross_check` command, `reader/checks.py`.
- Data: four new tables and six new columns on `RollCall` (existing roll calls keep origin "editor"); the counts of a roll call and the position of its list of names may now be empty (a vote that was not read). No fetched data is changed.
- Not edited, because other work is open on them: `docs/DEPLOYMENT.md` (needs a paragraph on `import_votes`), `reader/changes.py`, `sources/refresh.py`, `legislation/diffing.py`.
