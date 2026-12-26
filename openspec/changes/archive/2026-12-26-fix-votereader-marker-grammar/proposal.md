## Why

The cross-check fix plan (item VOT-3) found that the vote reader (`proceedings/votereader.py`, vote-reader-0.2)
accepts one exact spelling for each marker and heading, so a line printed otherwise is read as a name, a note or a
remark (diagnosed patterns vote:P1 to vote:P4): an electronic count headed French first (s12, s22), numbered quorum
counts marked "(Elektronische telling/comptage électronique 1)" in a report whose section of counts follows "Dit
verslag heeft geen bijlage." (s48, s49, s50, s96), markers "(Stemming/vote 138 )", "(Stemming/vote1 )" and
"(Vote/stemming 61)" (s60, s127, s117), and an annulled vote "(geannuleerd/annulé)" whose list was swallowed as names
of the vote before it (s60). Fix item VOT-1 also found that a marker with neither counts nor an electronic-count
sentence was stored as carried over even when no question carries a result over (s92, s110).

## What Changes

- `votereader.py` (vote-reader-0.3) gets its own grammar: a marker is the two words of one kind of vote in either
  order around "/", with optional spaces and the number after (or before) them; the words of an electronic count
  state the form "count". An annex heading is the two words of a vote by name or of a count in either order around
  any dash, ":" and the number, and a status in brackets. "(geannuleerd/annulé)" and the body sentences "(Stemming nr.
  43 is geannuleerd.)" / "(Le vote n° 43 est annulé.)" make a vote annulled; any other status makes it not read. A list
  of names stops at any paragraph shaped like a heading; an unknown heading of that shape is noted. The section
  "ELEKTRONISCHE TELLING / COMPTAGE ELECTRONIQUE" opens the annex. The form is what the body states, otherwise what the
  annex heading states. `carried_over` is set only when the carry-over question stands before the marker.
- `RollCall.status` (migration 0003): "" or "annulled". `bulkvotes.store_sitting` stores it (`totals_agree` false, no
  ballots) and counts annulled votes apart; `import_votes` prints the count when there is one.
- The sitting page lists annulled votes under their own heading; the list of sittings, the coverage figures, the votes
  CSV (`status` column) and the votes JSON (`status`, `read` false) say so.
- Tests: `tests/test_votereader_grammar.py`; the VOT-1 check tests now simulate the reader's old misses on the stored
  rows, since the reader no longer makes them.

Not in this change: the carry-over phrase "een vorige stemming" (s102), the green-lights sentence (s48 to s50, s92),
"quorum not reached" (s110) and the other vote:P5 to vote:P13 patterns (VOT-4); the vote checks themselves
(`crosscheck/`, VOT-1 and VOT-2), which do not yet know a stored annulled vote; sitting 78 (VOT-5).

## Impact

- vote-numbers on legislature 56: disagree 12 to 3 (s60, s81, s102), agree 145 to 154. vote-totals: s60 becomes a
  disagreement because the check compares the annulled vote 43 as a vote read (a change for `crosscheck/sittings.py`).
- Votes not read 21 to 18, reader notes 58 to 23, markers 2,142 to 2,162.
- A new migration in `proceedings`: fix item VOT-5, which also adds one, must be based on this one.
