## Why

The cross-check fix plan (item VOT-1) found that the "independent" second reading of the votes (`crosscheck/votes.py`,
vote-count-0.1) used, character for character, the regular expressions of the vote reader (`_MARK`, `_ANNEX_NAMED`,
`_ANNEX_COUNT`). Every marker or heading spelling one missed, the other missed, and the check reported the shared miss
as agreement (diagnosed pattern vote:P0): s49 (a numbered quorum count missed by all three), s117 (14 markers
"(Vote/stemming 61)"), s127 ("(Stemming/vote1 )"), s60 vote 43 (an annulled vote). The check also compared only the
sets of distinct numbers, so a missed second marker of a number already seen, or a heading the reader did not find in
the annex, could never show.

## What Changes

- `crosscheck/votes.py` gets a recogniser of its own (vote-count-0.2): lines in a normal form (no spaces, accents
  folded, lower case); a marker is a bracketed line of two label words ("stemming"/"vote" or "elektronische
  telling"/"comptage électronique") in either order with a number; an annex heading is two label words joined by any
  dash in either order, ":" and a number, and a status in brackets ("annulled" for "(geannuleerd/annulé)"); any line
  shaped like a heading ends a list of names. It counts every occurrence of a marker, how many follow a carry-over
  question, the form the body states, and lists every sign of a vote held (result sentence, carry-over question,
  block of counts) that no marker numbers, and the numbers missing from 1..n. It imports nothing from the reader.
- The vote-numbers check (`crosscheck/sittings.py`) compares, besides the three lists of numbers, each vote: the
  reader's stored questions (one per marker it met) and how many are carried over against the markers printed; the
  reader's line in the annex against the heading found; the stored form against the form the body or the annex
  states; the numbers 1..n without a gap (an annulled vote printed in the annex is no gap); and no sign of a vote left
  without a number. `_units` adds each stored vote's question counts and annex flag (an aggregate query).
- `about.py`: the methods, shares and agreement texts of vote-numbers say this.
- No change to the vote reader, to vote-totals' rules, to `RULES` (the `COUNTER` bump and the new stored fields change
  every digest) or to the reason classes.

Not in this change: fixing the reader (VOT-3, VOT-4), the comparison of the counts and the "no annex" definition
(VOT-2), sitting 78 (VOT-5).

## Impact

- vote-numbers on legislature 56 rises from 7 to 12 disagreements before VOT-3 and VOT-4 bring it down (expected by the
  plan). vote-totals is unchanged.
- `crosscheck/sittings.py` is also owned by VOT-2: the edit is limited to `_units` and the vote-numbers block.
