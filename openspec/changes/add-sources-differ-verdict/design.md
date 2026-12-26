## Context

`crosscheck/runner.py` held the units, the verdict rules and the tolerances of eight checks, the shared `Outcome` and
the loop; every digest held the one constant `RUNNER = "cross-check-0.2"`. The cross-check fix plan runs several
items side by side, each owning one check's rules, and needs two end states besides agreement: "the sources differ"
and "cannot answer, for this named reason".

## Goals / Non-Goals

Goals: a place for both end states, enforced where an outcome is made; one file and one rules version per check; the
same verdicts as before on every row. Non-goals: moving any row to `conflict`, renaming or splitting today's reasons
beyond the branches of the code, any change to a method.

## Decisions

- **`crosscheck/outcome.py` holds what every check shares**: `Outcome`, `method`, `CouldNotRun`, `load_copy` (the
  stored copy of a file), `Unit`, `unit_key`, `digest` and the reason-class rules. The rules files import it, and
  `runner.py` imports the rules files to build `CHECKS`; with `Outcome` in `runner.py` the two would import each
  other, and importing a rules file first would fail. `runner.py` re-exports the shared names, so it still offers
  `Outcome`, `method` and `unit_key` (the plan names `Outcome` as the runner's).
- **`CHECKS` maps a check to its rules module.** Each module has `units(legislature, dossier)`, `RULES` and
  `REASONS` ({reason class: words}). The page-rules check's constant is `RULES = "page-rules-0.1"` in
  `rules/page.py`; `facts.RULES` stays the method version of the five rules.
- **The digest is `sha256([RULES of the check, kind, inputs])`.** The inputs lists are those of before, unchanged and
  in the same order, so a row's old digest can be recomputed from the new code with `RUNNER` in place of `RULES`: the
  verification compares each recomputed row with the row stored before for the same inputs.
- **Methods are called through their modules** (`bounds.by_article_run`, `pdfwords.read_pages`,
  `facts.read_keywords`, `outcome.load_copy`), as before, so that tests can replace one.
- **`Outcome.__post_init__` refuses**: an unknown verdict; `unanswered` without `detail.reason_class`, or with one
  that is not a key (lower case, digits, hyphens); a reason class on any other verdict; `conflict` unless
  `detail.printed` is a list of at least two entries, each `{value, source, place, read_by}` with a value, a source
  and a place that are not empty and at least two distinct readings in `read_by`, every source different and the
  values not all the same. The second reading of a source is what "within each source, the methods reading it
  agree, or a second reading confirms the value" comes to: `read_by` names them. The run also refuses a reason class
  the check does not list in `REASONS`; that refusal and an `Outcome` refusal make the unit fail, named in the
  command's errors, with nothing stored for it.
- **Reason classes are taken from the branch of the code, never from the words of a message.** Where a plan
  name fits a branch exactly it is used (`pointer`, `no-bookmarks`, `no-author-listed`, `no-numbered-vote`);
  elsewhere the key names the branch:
  - version-bounds: `pointer`, `pointer-not-stored` (the finder reads a pointer, no version is stored),
    `refused-at-store`, `not-found` (the finder's own reason in the summary), `version-not-in-blocks`,
    `only-first-way`;
  - pdf-text: `second-reader-failed`; document-facts: `nothing-to-compare`; page-rules: `no-values-printed`;
  - change-counts: `version-not-located`; amendment-numbers: `second-reader-failed`, `reader-refused`;
  - document-parts: `second-reader-failed`, `no-bookmarks`, `no-part-bookmark`, `reader-refused`;
  - sheet-signatories (`signatories.compare`): `no-signature-read`, `signature-not-joined`, `no-author-listed`,
    `author-not-joined`, `signatures-incomplete`. When both sides fail, the signature side's reason is the class
    (the order in which the summary names them); the summary names both;
  - vote-numbers: `second-reader-failed`, `reader-refused`; vote-totals: the same, `no-vote-read` and
    `no-numbered-vote`.
- **Summaries are unchanged**: they are the plain sentence. The totals of the command append to each line
  `(<class> <count>, …)` after "not comparable N" and then `; the sources differ N`, so the earlier text of the line
  stays as it was.
- **The migration only adds a choice** (`AlterField` of `verdict` on both models): `sqlmigrate` gives no SQL on
  SQLite, and on PostgreSQL Django writes no SQL for a change of choices either.

## Risks / Trade-offs

- [Every row is computed again once] → about 20 minutes for legislature 56 on the local copy; the command is
  resumable.
- [A rule file's version bump recomputes only its check] → intended; a change to `outcome.py` changes no digest, so a
  change there that alters verdicts must bump the `RULES` of each check it touches.
- [Interim reason classes] → the owning items of the fix plan rename or split them; each such change bumps that
  check's `RULES`.
