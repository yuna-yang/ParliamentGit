## Why

The cross-check fix plan (item VOT-4) found that one problem makes the vote reader (vote-reader-0.3) refuse a whole
vote or orphan its question. After VOT-3, 18 votes of legislature 56 are stored as not read and 7 notes remain, from
these diagnosed patterns:

- vote:P5: "Mag de uitslag van een vorige stemming ook gelden" (s102, vote 37, 8 questions) means an earlier vote that
  the marker names, not the vote taken just before; and a problem with a carried-over marker refuses the vote taken.
- vote:P6 and vote:P2: the result of an electronic count printed only as "Er branden 53 groene lichtjes" (s48, s92) or
  not at all in the body (s49, s50).
- vote:P7: "65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." (s110 v1 and v2; and s155 v2,
  found by this item's census, stored today as an ordinary vote of 74 yes).
- vote:P8: an explanation of vote between a question and its marker orphans the question (s72, s95, s97).
- vote:P9, vote:P10, vote:P11: the report prints no names for a vote whose counts it prints (no annex, s81; "Wegens
  technische redenen is het detail van de stemming niet beschikbaar", s140 v4; the file ends after "Onthoudingen 20",
  s145 v8).
- vote:P12 and vote:P13: the Chamber prints two different values (body 126/7/0, annex 126/0/7: s135 v10, s146 v12, s159
  v21; a printed total that is not the sum of the counts: s102 v38, s159 v20, s159 v29).
- vote:P17: the Dutch question prints (1696/5), the French (1695/5) (s146 v26, 6 questions), and the union is stored,
  so dossier 1695 lists six votes about another bill. "verslag nr. 519/1" without brackets is not read (5 headings).

## What Changes

- `proceedings/votereader.py` (vote-reader-0.4): a problem marks the smallest unit it touches. A carry-over problem
  marks the question (`Question.not_read`), never the vote taken. "een vorige stemming / d'un vote précédent" means the
  vote the marker names, taken earlier in the sitting. The green-lights sentence gives the body figure of a count; a
  count whose body prints no figure is read from the annex. The participation sentence with "het quorum is niet
  bereikt" gives the status "no-quorum" and the figure of members who took part. An explanation of vote (a numbered
  speech, or a member asking the floor, closed by "Begin van de stemming") keeps the question. Counts that differ
  between body and annex, a printed total that is not the sum, and questions whose two languages print different
  documents are kept with both printed values in `Vote.conflicts`. A vote whose names the report does not print (no
  annex, the technical-reasons sentence, the file ends after a count) keeps its counts with `names_not_printed`.
  "verslag nr. n/m" / "rapport n° n/m" is read as a reference.
- Model (migration 0004): `RollCall.status` gains "no-quorum" (field widened to 12), `RollCall.names_not_printed`,
  `RollCall.conflicts`, `VoteQuestion.not_read`. `bulkvotes.store_sitting` stores them; ballots are kept for votes
  with a conflict or without quorum.
- Pages, exports and coverage show the status, the conflicts ("printed total 141; the counts add up to 145") and the
  names not printed; a vote with a conflict or without quorum counts as read.

Not in this change: the vote checks (`crosscheck/`, VOT-2), which must read the new fields; sitting 78 (VOT-5);
vote:P15 (s68, kept as a note).

## Impact

- Votes not read 18 to 0; notes 7 to 1 (s68); 6 references of s146 v26 dropped, 5 headings gain a reference.
- vote-totals on legislature 56 will show new disagreements until VOT-2 reads the new fields (listed in the README).
- A new migration in `proceedings` (0004): VOT-5's migration must be based on it.
- The test changes that are intended: a carry-over problem no longer refuses the vote taken
  (`test_previous_vote_must_be_the_one_taken_just_before`, `test_question_names_another_vote_than_the_marker`,
  `test_a_marker_with_neither_counts_nor_the_question_about_an_earlier_result`); a report without annex stores its
  votes as read without names (`test_a_report_without_annex`); a differing body and annex or a misprinted total keeps
  the vote with a conflict (`test_counts_at_the_vote_and_with_the_names_differ`, `test_total_is_not_the_sum`,
  `test_electronic_count_must_agree_in_both_languages_and_with_the_annex`); the VOT-3 quorum scenarios.
