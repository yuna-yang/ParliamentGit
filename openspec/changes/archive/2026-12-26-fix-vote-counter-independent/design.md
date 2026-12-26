## Context

Plan rule 6 (independence): no crosscheck method imports a rule from `proceedings/votereader.py`, and where two methods
follow the same definition each implements it in its own code by a different algorithm. The reader matches exact
spellings with regular expressions over paragraphs from an HTML parser; the check now compares normalised lines by
their words with plain string operations.

## Decisions

- **Normal form.** NFKD, combining marks dropped, every whitespace character dropped, lower case. Spaces carry no
  information for the labels ("(Stemming/vote 138 )" and "(Stemming/vote1 )" are markers); a consequence is that
  "…: 4 5" reads as 45, which no report prints.
- **Marker.** "(" + two different words of one label pair split by "/" + a number before or after + ")". The
  electronic-count words state the form "count"; "stemming/vote" states none (the reports use it for counts too, s92).
- **Body form.** "named" when a block of counts follows the marker, "count" when the sentence of an electronic count
  follows or the marker's words say so; nothing otherwise (a carried-over marker states no form).
- **Occurrences.** Each marker line counts; it is "carried" when a carry-over question stands within 3 lines before it.
  The reader's answer is what it stored: one VoteQuestion per marker it met, with its carried-over flag.
- **Signs without a number.** The result sentence ("Uitslag van de stemming / Résultat du vote") and the carry-over
  question with no marker in the next 3 lines, and a block of counts no marker precedes, are listed and make the row
  disagree. The sentence of an electronic count is no sign: s117 prints one count (art. 61 of the Rules) without a
  number, which is not a numbered vote. Census over the 158 reports of legislature 56: 2,162 markers, 0 such signs.
- **Annex heading.** The label is split at the last ":", dashes of any kind are one dash, the two words must be a pair;
  the number must be followed by nothing or a bracket. "(geannuleerd/annulé)" is "annulled", any other bracket is kept
  in normal form.
- **Gap.** Over the union of the three methods' numbers: an annulled vote that is printed is in the annex list and so
  is no gap. A number no method finds is a gap, counted in the measure.
- **Where the rule lives.** The per-vote comparison is `sittings._number_differences`, next to the verdict; the
  method stays pure (bytes in, numbers out). `RULES` is not bumped: VOT-2 bumps it, and the digest already changes.

## Risks

- `sittings.py` is edited by VOT-2 at the same time: a merge conflict in the vote-numbers block is likely and is
  resolved by keeping both (this change's per-vote comparison, VOT-2's "no annex" definition).
- A label printed with words neither recogniser knows is still missed by both; the sign list catches it only when the
  ritual sentence, the carry-over question or a block of counts is printed with it.
