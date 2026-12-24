# Design

## Context

Verified 2026-12-24: plenary reports at `/doc/PCRI/html/{legislature}/ip{NNN}x.html` are Word-exported HTML (windows-1252, 0.3-1.3 MB), bilingual in one file; roll calls appear as `Vote nominatif - Naamstemming: 001 / Oui 045 Ja / <comma-separated names>` followed by No and Abstentions lists. Names have no IDs. Hand votes have no ballots. One session report (56/ip100x) showed no matching text, so the parser must report "no roll calls found" explicitly.

## Goals / Non-Goals

**Goals:** correct ballots for case A votes 071 and 072; explicit gaps; reuse of snapshot and failure conventions from item 1.
**Non-Goals:** NLP, identity inference beyond exact roster match, committee votes, Senate.

## Decisions

1. Parse with lxml on the decoded report; locate blocks by the printed markers in both languages, not by Word style classes (which drift).
2. Member roster is a manifest-supplied file for the pilot (name, key, party, from/to dates), because no machine-readable roster was found on the Chamber site; bringing it from the Chamber member pages is a later change.
3. Ballots store the printed name always; the member link is optional.
4. Roll-call identity = (sitting, vote number as string); the dossier link is by the document number cited in the subject text, shown as "link stated in the report", with an editor override later.

## Risks / Trade-offs

- Word-export HTML is fragile → fixture from the real report plus drift test; fail loudly.
- Roster maintenance by hand for the pilot → acceptable for two cases; revisit at item 6.
- The subject-to-document link is textual → shown as stated, never as a derived fact.
