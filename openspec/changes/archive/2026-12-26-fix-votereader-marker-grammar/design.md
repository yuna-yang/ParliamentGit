## Context

The vote reader and the second reading of the votes (`crosscheck/votes.py`, VOT-1) must stay independent: the check
normalises every line (no spaces, accents folded, lower case) and compares word sets. The reader therefore keeps its
own algorithm: regular expressions over the paragraph text as the HTML parser gives it, with explicit alternatives for
the two word orders, `\s*` where the reports put or omit spaces, `[ée]` for the accents, and a character class of
dashes. It imports nothing from `crosscheck`, and a test says so.

## Decisions

- **Marker.** `^\(\s*(n\s*)?(stemming\s*/\s*vote | vote\s*/\s*stemming | elektronische telling / comptage électronique,
  either order)\s*(n)?\s*\)$`, case-insensitive, exactly one number. The count words set `form` and `body_form` to
  "count" before the block of counts is looked for; a count marker followed by a block of counts of a vote by name is
  not read, one followed by no "Uitslag van de telling" sentence is not read with that reason (the green-lights sentence
  is VOT-4).
- **Form.** `Vote.body_form` holds the form the body states (marker words, block of counts, sentence of a count). The
  annex heading gives the form when the body states none (s92: a marker followed by prose, headed as an electronic
  count); when both state one and they differ, the vote is not read, as before.
- **Annex heading and status.** Either order, any dash (`-`, U+2010 to U+2015, U+2212), optional spaces, ":" and the
  number, an optional bracket. "(geannuleerd/annulé)" sets `status = "annulled"` and the block under it is not read; a
  status the reader does not know makes the vote not read with the status quoted. A body sentence stating a vote
  annulled sets the same status and is not a remark (the French one used to be attached to vote 42 as a remark).
- **Annulled vote.** Stored with `status = "annulled"`, `not_read` empty, no counts, no ballots, `totals_agree` false;
  `body_index` is the body sentence that states it, if any. A vote the report states annulled and also marks as taken
  is not read. Chosen over storing it as not read: the plan's definition (vote:P4) is a status, and "not read" would be
  untrue (the vote was read) and block VOT-4's target of no vote not read.
- **End of a list of names.** Any annex paragraph ending in ":" and digits (and an optional bracket) closes the block
  above it; one that is no known heading is noted and what follows it up to the next heading is not read.
- **Annex start.** The first section that is "DETAIL VAN DE NAAMSTEMMINGEN" / "DÉTAIL DES VOTES NOMINATIFS" or exactly
  "ELEKTRONISCHE TELLING" / "COMPTAGE ELECTRONIQUE" (role `section`). "No annex" stays decided from the sections.
- **Carried over.** `q.carried_over = bool(asked_before)`: the refusals are unchanged, the flag no longer claims a
  carry-over where no question asks for one (s92, s110).

## Risks

- A looser heading rule could match a name: no printed name ends in ":" and digits; the census over the 158 stored
  reports changed only the sittings of the diagnosis (12, 22, 48, 49, 50, 60, 92, 96, 102, 110, 117, 127).
- The check does not read `RollCall.status`: s60 stays a vote-numbers disagreement (vote 43 has no marker by nature)
  and becomes a vote-totals disagreement (the annulled vote is compared as read). Reported for VOT-2's file.
