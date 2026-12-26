## Context

Censuses over the 158 stored reports of legislature 56 (2026-12-26, work copy, archive only) settle the grammar:

- carry-over questions: 540 "de vorige stemming" / 540 "du vote précédent" (one printed "Peut-onconsidérer"), 155
  "stemming n" / "du vote n", 8 "een vorige stemming" / "d’un vote précédent" (s102 only): 703 in all, each pair of
  one kind;
- the green-lights sentence "Er branden n groene lichtjes; de andere lichtjes spelen geen rol." 3 times (s48 v1, s92 v1
  and v2), Dutch only;
- the participation sentence "n leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." / "n membres ont
  pris part au vote. Le quorum n'est donc pas atteint." 3 times (s110 v1 and v2, s155 v2); "Het quorum is (niet)
  bereikt." alone after a count marker is the result of a quorum count (s49, s50);
- text between a printed question and the next marker, other than the sentences of the voting: 3 questions in all
  (s72, s95, s97), each an explanation of vote; no question is followed by other text before a heading or a second
  question;
- questions whose Dutch and French lines print different references: 6 (s146 v26);
- the technical-reasons sentence once (s140 v4); "verslag nr. n/m" without brackets in 5 headings.

## Decisions

- **Smallest unit.** Three units: the question (`Question.not_read`), the names (`Vote.names_not_printed`, no
  ballots, counts kept), the vote (`Vote.not_read`, as before). A printed conflict is no problem of a unit: the vote is
  read, both values are kept in `Vote.conflicts`, and the ballots are the names the annex prints (owner default,
  decision Q12).
- **Carry-over.** `_CARRIED` names its kind: `previous` ("de vorige", "du vote précédent"), `earlier` ("een vorige",
  "d’un vote précédent"), or the number. `previous` needs the marker's vote to be the vote taken just before; `earlier`
  needs it to have been taken earlier in the sitting; a number must be the marker's. Two lines of different kinds, or
  any failed condition, mark the question with the reason and keep it carried over (the report asks for it). A marker
  with no counts, no sentence of a result and no carry-over question marks its question when its vote was taken
  earlier, and refuses the vote when it was not (then the vote has no result printed at all).
- **Counts in prose.** A count's body figure is "Uitslag van de telling: n", or the green-lights sentence (fixed
  wording, matched at the start of the paragraph). A count whose body prints neither is read from the annex with no
  body figure. A marker without count words followed by either sentence states the form "count" (s92).
- **No quorum.** The participation sentence, in the paragraphs right after the marker or its block of counts, together
  with "quorum is niet bereikt" / "quorum n'est (donc) pas atteint" in the same paragraph, gives `status = "no-quorum"`
  and `body_total` = the figure. A block total or the other language that prints another figure is a conflict. The
  names are kept as ballots; the sentence is the result as printed; the pages say "quorum not reached, n took part",
  never a rejection.
- **Conflicts.** `Vote.conflicts` is a list of `{unit, words, values: [{source, place, what, value}]}`; `source` is one
  of `crosscheck.outcome.PRINTED_SOURCES` ("body of the report", "annex of the report", "Dutch column", "French
  column"), `place` is "paragraph n". Units: `counts` (body against annex, also of a count), `total` (the body's total
  against the sum of its counts: both in the body), `took-part` (the participation figure against the block total or
  the other language), `references` (a question's Dutch and French references; `questions` lists the markers of the questions that print
  it, so the same difference in questions carried over is one conflict). The
  reader writes no outcome of a check: VOT-2 reads these and decides.
- **Names not printed.** Only where the report shows it: no annex section at all; the technical-reasons sentence under
  the heading (counts read without names); a block that ends the file after a count greater than 0 with no name.
  A missing list in an annex that exists, or a short list in the middle of the annex, stays a refusal (it may be the
  reader's miss).
- **Explanation of vote.** After a question, a numbered speech or a line "… vraagt het woord" / "… demande la parole"
  opens the floor; the question stays the question of the next marker if "Begin van de stemming" (or the carry-over
  question) stands after the floor and before the marker, and no heading or second question intervenes. Any other
  text orphans the question as before.
- **References.** In a question printed in both languages whose references differ, no reference is stored, the
  question is marked, and a `references` conflict is kept. "verslag nr. n/m" / "rapport n° n/m" is read like a
  bracket, with the same check on the number of digits.
- **Storage.** Migration 0004: `RollCall.status` max_length 12 with "no-quorum"; `RollCall.names_not_printed` (text),
  `RollCall.conflicts` (JSON list); `VoteQuestion.not_read` (text). `totals_agree` is false for every vote with a
  status, a conflict or names not printed. A vote is read when `not_read` is empty and its status is not "annulled".

## Risks

- The vote checks (`crosscheck/sittings.py`) treat every vote with an empty `not_read` as read and compare its stored
  ballots: votes with a conflict, without quorum or without printed names will show as vote-totals disagreements until
  VOT-2 reads `status`, `conflicts` and `names_not_printed`.
- The printed total and the sum of the counts both come from the body: `outcome._refuse_printed` needs two sources,
  so VOT-2 must present the body (counts and total) against the annex (counts and names).
- Ballots of a vote without quorum and of a vote whose body and annex differ are kept and listed on member pages with
  that state; the owner may prefer to hide them.
