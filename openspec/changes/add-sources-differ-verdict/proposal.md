## Why

The cross-check fix plan (preparatory item PREP-1) fixes each disagreement of the cross-checks at its root, until the
methods agree. Two kinds of rows may stay different at the end, and today neither has a place:

- rows where the Chamber's own documents print two different values (a date mistyped on the dossier page, a sheet
  that numbers one amendment differently in Dutch and in French): the methods are right and the sources differ;
- rows that no method can answer, for a reason that can be named ("the document only says that its text is that of
  another document", "the sitting has no vote"). Today such a row is "not comparable" with a sentence, but the reason
  has no fixed key, so it cannot be counted or held to a target.

Also, every check's verdict rules sit in one file (`crosscheck/runner.py`) and share one version (`RUNNER`), so later
fixes to different checks would edit the same file and every fix would recompute every check.

## What Changes

- A new verdict `conflict`, shown as "the sources differ", for `CrossCheck` and `SittingCheck` (a migration that only
  adds the choice). The shared `Outcome` refuses it unless `detail.printed` lists at least two values, each from a
  different printed source, each with its place and with at least two readings that give it, and not all equal.
- Every `unanswered` row carries `detail.reason_class`, a fixed key from the list of its check, beside the plain
  sentence of its summary. `Outcome` refuses an `unanswered` row without one, and a reason class on any other
  verdict; the run refuses a key its check does not list (the unit is named as failed, nothing is stored for it).
- Each check's units and verdict rules move from `runner.py` into `crosscheck/rules/<check>.py`, with the tolerance
  constants of that check and a constant `RULES = "<check>-rules-0.1"` that goes into the check's digest in place of
  the shared `RUNNER`; `crosscheck/sittings.py` gets `RULES = "sittings-rules-0.1"` for the vote checks. The shared
  `Outcome`, `method`, the loading of a stored copy and the unit key move to `crosscheck/outcome.py`; `runner.py`
  keeps the loop and the totals and re-exports the shared names.
- No verdict changes: every row is computed again once (every digest changes) and gets the verdict, summary, measure
  and answers it had, with the reason class added to the detail of an `unanswered` row.
- `cross_check` prints, per check, the rows whose sources differ and the not comparable rows per reason class.
- `/checks/<legislature>/` and its view of one dossier count "the sources differ" in both tables, list such rows,
  show what each source prints, where and read by which methods, and say for a row that is not comparable which
  reason class it has, in words. `about.py` explains both. The page of a sitting words a conflict as such and shows
  the printed values. The line on the dossier and comparison pages words a conflict as such.
- `/downloads/cross_checks.csv` and the `cross_checks` list of the JSON working copy gain the reason class and the
  printed values.

Not in this change: any row that becomes `conflict` (the owning items FCT-1, HDG-1, SIG-1, VOT-2 and VOT-4 move their
rows there), any new or changed reason class beyond naming today's branches, any change to a method.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `extraction-cross-check`: the verdict "the sources differ", the reason classes of "not comparable", one rules file
  and rules version per check, the totals and pages that show both.
- `data-downloads`: the cross-checks file carries the reason class and the printed values.
- `releases-api`: the cross-checks of the working copy carry the reason class and the printed values.

## Impact

- Code: `crosscheck/outcome.py` (new), `crosscheck/rules/*.py` (new), `crosscheck/runner.py`, `crosscheck/sittings.py`,
  `crosscheck/signatories.py` (the reason class of each branch that does not compare), `crosscheck/models.py` and
  migration `0005_sources_differ`, `crosscheck/about.py`, the `cross_check` command, `reader/checks.py`,
  `reader/sittings.py`, `reader/templates/reader/checks.html` and `sitting.html`, `releases/datasets.py`,
  `releases/export.py`.
- Tests: `tests/test_crosscheck_conflict.py` (new); `tests/test_crosscheck.py` follows the moved names.
- Docs: README ("Verified", layout), `docs/DEVELOPMENT-PLAN.md` 7.1, `docs/API.md`, `docs/DEPLOYMENT.md` (the
  totals line of `cross_check`).
- Data: every stored cross-check row is computed again once by the next `cross_check` run.
