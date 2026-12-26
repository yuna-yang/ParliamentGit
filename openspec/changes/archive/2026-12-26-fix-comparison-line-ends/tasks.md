# Tasks

## 1. Measure before the rule

- [x] 1.1 On the local copy, dump the paragraphs of every comparison of legislatures 55 and 56 with their stored lines and count the reworded paragraphs that differ only around a line end (Dutch and French); done when the counts are written down for the README
- [x] 1.2 Read 56K1754 and the ten comparisons with the highest share of reworded or of removed plus added paragraphs, and classify the causes with counts; done when each cause has a count and a decision (rule or stated limit)

## 2. Words broken at a line end

- [x] 2.1 Tests first in `tests/test_compare.py`: soft and non-breaking hyphen at a line end, both directions, Dutch and French, hanging hyphen, compounds that must compare as before, a break beside a real change, no stored lines; done when they fail for the right reason
- [x] 2.2 `TextStage.printed()` and `lines_of()`: paragraphs with their stored lines, also for blocks the version finder trims; verified by `StoredLinesTests`
- [x] 2.3 Engine: read a break the other way only where that makes the place equal; `Row.line_ends`, `Comparison.line_ends`; engine version `diff-0.3`; verified by the tests of 2.1
- [x] 2.3a Found by comparing every stored comparison in both directions: a hanging hyphen whose words come back later in the paragraph (56K1766) was read from the line end in one direction only; the other reading now holds the space the other printing has; a test for it and one for a reading that is given up, both in `LineEndTests`
- [x] 2.4 Comparison page: statement above the result, limits note; both sides shown as printed; verified by the page test in `StageTests`

## 3. Headings inside a block

- [x] 3.1 Tests first: the block of 56K1754, French forms, a heading with the note of its former number, lines that are not headings; done when they fail for the right reason
- [x] 3.2 `cut_headings()` before the existing joins, `headings_cut()`; verified by `HeadingLineTests`
- [x] 3.3 Comparison page states the number of places; verified by the page test

## 4. Counts, coverage and JSON

- [x] 4.1 Tests first in `tests/test_change_overview.py`: a broken word leaves the paragraph unchanged and is counted apart; a divided block is counted; coverage figures; JSON keys
- [x] 4.2 Two columns on the stored counts with a migration, `summary-0.3`, `summarise()`, coverage figures, `change_summary` keys; verified by 4.1 and `makemigrations --check --dry-run`
- [x] 4.3 Limits beside the counts and on the overview reworded; verified by the updated assertions

## 5. Releases

- [x] 5.1 Test first in `tests/test_releases.py`: a working comparison that read a line end does not offer the release; the release comparison marks the word
- [x] 5.2 `FrozenStage.printed()`, the sentence on the release comparison page, the pinned-link condition; verified by 5.1
- [x] 5.3 Digests of the release JSON and pages on the local copy before and after; done when every release JSON is byte-identical and the page difference is listed

## 6. Refresh reads the main document of a pending bill

- [x] 6.1 Tests first in `tests/test_refresh.py` with the existing fakes: new bill gets its text, event and search entry; a main document that holds a text is not requested; limit reached; failed request; not a PDF
- [x] 6.2 `main_documents()` and the list walked by `_Refresh.texts()`; existing refresh tests updated where a pending dossier now gets a request; verified by `tests.test_refresh`

## 7. Run on the local copy and documents

- [x] 7.1 `migrate`, `build_change_summary 55` and `56` on the copy; totals before and after per language; pages of 56K1754, 56K1698, 56K1750, 56K481 opened through the test client
- [x] 7.2 Remaining share of unchanged text shown as changed measured again with diff-0.3 and written into the page notes
- [x] 7.3 README (status, dated entry under Verified with the limits and the version of the hand check, correction of the figures of the two bulk runs of 25 December 2026), `docs/API.md` (engine name, two keys, when the release address is offered), `docs/DEPLOYMENT.md` (one sentence on the refresh; its existing rule "run `build_change_summary` after every `migrate`" covers the commands after the merge), plan table
- [x] 7.4 Full test suite, `openspec validate fix-comparison-line-ends`, `makemigrations --check --dry-run`, `git status`

## Workflow follow-up

- Archive the change so that `openspec/specs/` is current.
- After the merge, on the main database: `migrate`, `build_change_summary 55`, `build_change_summary 56`.
