# Proposal

## Why

The product's central trap is mistaking sponsorship for support. Case A (55K3719) needs the sponsor of amendment No. 2 shown voting *no* on the amendment and *abstaining* on the whole proposal. Individual roll-call ballots exist only as name lists inside plenary-report HTML (verified 2026-12-24), so a parser plus a member roster is needed.

## What Changes

- Plenary sittings and their roll calls become stored records: sitting, vote number (string), subject text as printed, outcome counts, and one ballot per listed member and choice.
- Parse the Chamber plenary report HTML (Word-exported, bilingual NL/FR in one file) for roll-call blocks `Naamstemming / Vote nominatif`.
- Resolve member names against the membership roster at the sitting date; unresolved or ambiguous names are queued for review and shown as unresolved, never merged by surname.
- Check totals: yes + no + abstain equals the printed total, and the listed names match the printed counts; mismatches become review items, not silent data.
- Extend the dossier page with the vote record per document or whole proposal; a withdrawal is shown as an event without a ballot.
- Out of scope: hand votes (no individual ballots), committee votes, amendment-to-article targeting, comparison, Senate.

## Capabilities

### New Capabilities
- `plenary-votes`: stored plenary sittings, roll calls and individual ballots with checked totals and explicit gaps.

### Modified Capabilities

## Impact

New models and migration (`Sitting`, `RollCall`, `Ballot`, `Member`), a plenary-report parser in `sources`, extra manifest source kind `plenary-report`, reader template section. Depends on work item 1 (`add-evidence-foundation`) being reviewed and merged.
