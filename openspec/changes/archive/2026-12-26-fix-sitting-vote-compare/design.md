## Context

Two program methods read each plenary report: the vote reader (`proceedings/votereader.py`, HTML paragraphs and a
state machine) and the second reading (`crosscheck/votes.py`, plain text, lines in a normal form). The two must share
the stored file and the Chamber's words only (a test fails on an import or a reader pattern in the check). Verdicts
are refused by `crosscheck/outcome.py` unless they carry their evidence: "the sources differ" needs at least two
printed values, each from a different named printed source, each with two distinct readings.

## Decisions

1. **Compare place by place, not one triple per method.** Each vote gets, from each side, the same keys: status, counts
   at the vote, printed total, members who took part, counts in the annex, names counted. The reader's side comes
   from its stored fields (`body_*`, `body_total`, `yes/no/abstain`, ballots, `status`, a took-part conflict); the
   check's from its own reading. Equal keys are one place read twice. This gives every printed value two readings,
   which "the sources differ" needs; the old design had the body read once only.
2. **A missing value against a present one is a difference.** Both empty means "not printed there" (s49, s50 at the
   vote). Exceptions are structural only: an annulled vote (no figures), ballots when the reader stores that the names
   are not printed (the check must then count fewer names than the annex prints, or it disagrees), and a vote not read
   (compared on what the reader stored, not compared when it stored nothing).
3. **No annex is the check's own finding**: the sentence "Dit verslag heeft geen bijlage / Ce compte rendu n'a pas
   d'annexe" and no heading of a list and no annex title. The sentence alone is not enough: s2, s48–s50, s111, s144
   and s147 print it and an annex all the same. Then the annex method has no answer, with its reason, and a row can
   still agree on two methods (vote:P9), as the plan's target "vote-numbers unanswered 0" requires.
4. **Conflicts are derived, then compared with the reader's.** Once both readings agree on each place: body counts
   against annex counts ("counts"), printed total against the sum of the counts ("total"), members who took part
   against the total or the annex sum ("took-part"). The set of units must equal the units of the reader's stored
   conflicts (references left out); otherwise the row disagrees. The stored conflicts are not copied.
5. **One row, two printed values.** outcome.py allows one entry per source, and a sitting can have several
   conflicting votes (s159: 20, 21, 29). The row's `detail.printed` has two entries, "body of the report" and "annex
   of the report", whose value is the words for every conflicting vote ("for vote 20: 126 yes, 0 no, 19 abstentions,
   a total of 141; …") and whose place names each vote's paragraph (reader) and line (second reading). The value is a
   string, as the pages show it. `detail.conflicts` keeps the votes and units as data. outcome.py is unchanged.
6. **Patterns of the check's own.** Green lights: the normal line starts with "erbranden", digits, "groenelichtjes".
   Took part: digits then "ledenhebbendeelgenomenaandestemming" or "membresontprispartauvote". Quorum not reached:
   "hetquorumisnietbereikt", "lequorumn(')est(donc)pasatteint" with apostrophes removed; a majority not reached (s95)
   or "het quorum is bereikt" does not match. These are read in the three lines after the block, the count sentence or
   the marker, up to the next marker (s155 prints the took-part sentence after a block of counts). Names not available:
   a line holding "nietbeschikbaar" or "pasdisponible", at most three, between a heading and its counts. Each was
   counted over the 158 stored reports before it was written.

## Risks

- A wording that neither method knows still reads as "not printed" on both sides. The vote-numbers signs (result
  sentence, carry question, block of counts with no marker) and the series 1..n remain the guard for missing votes.
- The members who took part, when the Dutch and French sentences differ, are kept as a list and make the row disagree
  rather than a conflict: no such case in legislature 56.
