## Why

After the vote reader learnt to store what the report states (vote-reader-0.4: `RollCall.status` "annulled" or
"no-quorum", `names_not_printed`, `conflicts` with both printed values), the two checks of a sitting still read none of
it. On the work copy of legislature 56, vote-numbers had 2 disagreements (s60 annulled vote 43, s81 a report without
annex) and vote-totals 12, every one of them on the check's side (cross-check fix plan, item VOT-2; diagnosed patterns
vote:P7, P9, P10, P11, P12, P13, P16):

- vote-totals compared the stored ballots with the second reading's counts at the vote and in the annex, so a vote
  whose names are not printed (s81, s140, s145) or whose quorum was not reached (s110) disagreed, and a vote whose
  figures are printed as green lights (s48, s92) or not at all at the vote (s49, s50) had no second figure;
- an annulled vote (s60 vote 43) was counted as a vote with figures, and its number missed from the body's list;
- the places where the Chamber itself prints a figure twice, differently (s135 v10, s146 v12, s159 v21: body against
  annex; s102 v38, s159 v20 and v29: a total that is not the sum of the counts) were never shown as "the sources
  differ", and the printed total was not compared at all.

## What Changes

- The second reading (`crosscheck/votes.py`, vote-count-0.3) reads, with patterns of its own: the printed total of a
  block of counts; the green lights of an electronic count; the members who took part and the statement that the
  quorum was not reached, in the lines after a vote; the sentence that a vote's names are not available, between its
  heading and its counts in the annex; and whether the report has no annex (it says so and no heading of a list nor
  the title of an annex stands in it). It also gives the line of each vote's first marker and first heading.
- vote-numbers (`crosscheck/sittings.py`, sittings-rules-0.2): the body's numbers are its markers and the votes it
  states annulled; the stored status "annulled" is compared with what the body or the annex states; a report without
  annex leaves the annex method without an answer (with its reason), and the reader and the markers are compared.
- vote-totals: every stored vote is compared place by place: the reader's stored counts at the vote, total, members who
  took part, counts in the annex and ballots against the second reading of the same place (an annulled vote is not
  compared; ballots are not compared when the names are not printed, and the second reading must then not count as
  many names as the annex prints; a vote not read is compared on what the reader stored). A missing value against a
  present one is a difference. Where both readings agree on each place, the body and the annex are compared (counts,
  total against the sum, members who took part against the total); the units found must be those the reader stored as
  conflicts. A sitting with a difference disagrees; one whose only differences are between body and annex is "the
  sources differ", with two printed values (body: counts and printed total; annex: counts and names), each read by
  the reader and by the second reading, and the votes listed in `detail.conflicts`.
- New reason class `only-annulled` for a sitting all of whose stored votes are annulled.
- The digest of the sitting checks holds the stored status, names-not-printed flag, body figures, conflicts and places.
- `about.py`, the spec, README, DEVELOPMENT-PLAN 7.1 and DEPLOYMENT follow.

Not in this change: the vote reader (`proceedings/`), sitting 78 (VOT-5), and the document numbers that the Dutch and
French questions of s146 vote 26 print differently (no sitting check reads document numbers).

## Impact

- On the work copy: vote-numbers 157 agree, 0 disagree, 1 not comparable (s78); vote-totals 93 agree, 4 the sources
  differ (s102, s135, s146, s159), 0 disagree, 61 not comparable (60 `no-numbered-vote`, s78 `reader-refused`).
- The method answers of vote-totals change shape (one object per vote with its places); tests that read them change.
