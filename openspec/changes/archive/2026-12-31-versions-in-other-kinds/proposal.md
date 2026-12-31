# Versions in other kinds of main document, tables behind a budget, a code for every refusal

## Why
For 23 documents the finder said only that it does not handle the kind, and for six adopted budgets that the text is too long, although each prints a text with clear marks. Another 20 documents that point to one of these had no version either. The check read the kind of refusal from the first words of a sentence.

## What Changes
- The finder reads proposals to change the Rules, to set up an inquiry and to revise the Constitution, budgets, bills sent by the Senate, and the base text a committee prints in its report.
- A heading that opens with TABEL or TABLEAU in capitals starts an annex, with the heading of a part directly above it.
- A heading behind the date and signatures of a proposal opens a second text and is not taken for the proposal.
- The last French paragraph between the Dutch and the French date belongs to the text.
- Every refusal carries a code, which the check reads.
- The check tells tables behind an adopted text by the share of figures, and reads no second proposal behind a signed one.

## Impact
- Specs: detected-versions, extraction-cross-check
- Code: `legislation/stagefinder.py` (`stagefinder-0.5`), `crosscheck/bounds.py` (`article-run-0.4`, `alignment-0.6`), `crosscheck/rules/bounds.py` (`bounds-rules-0.5`)
- No migration. Rebuild: `find_versions`, `build_change_summary`, `read_discussion`, `cross_check`.
