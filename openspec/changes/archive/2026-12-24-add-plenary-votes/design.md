## Context

Measured on the two saved reports (sittings 304 and 272): 172 and 16 vote markers in the body, 72 and 16 annex blocks, no count mismatch. In sitting 304, 100 of the 172 markers repeat an earlier vote number without counts, after the question "Mag de uitslag van de vorige stemming ook gelden voor deze stemming? (Ja)". The count labels are printed Dutch-first or French-first depending on the chair's language at that moment.

## Decisions

1. **Roll call and decision are different records.** One roll call can settle many questions, so ballots hang on the roll call and each question is a decision pointing to it (kind `roll-call` or `carried-over`).
2. **The annex is the source of counts and names; the body block is the cross-check.** Both are stored. Annex inconsistencies (count ≠ names, a name twice, a name under two choices) are layout drift and stop the import.
3. **Only what concerns the dossier is stored:** items whose heading cites the dossier number, their votes, and those votes' annex blocks. A report is 1.7 MB; the rest stays in the archived snapshot.
4. **Subject = what is printed.** The "Vote sur … / Stemming over …" sentences before the marker; when none was printed (votes on a whole text), the agenda heading, flagged as such. The reference printed there is stored as printed and not interpreted: the report cites "(3719/2)" for amendments that are printed in document 004.
5. **Amendment links are the editor's, in the manifest,** with a mandatory note and a guard phrase (`subject_contains`). The software does not propose links. Alternative rejected: matching "amendement nr. 2 van Sander Loones" automatically — numbers restart per sheet and names repeat across sheets.
6. **Withdrawal** is a decision of kind `statement` backed by a verbatim quote that must occur in exactly one stored paragraph.
7. **Member = the printed annex name within a legislature.** No biography, no party (the annex prints none). Cross-source identity only by equality of all name words; zero or several matches are reported on the page as such.
8. **No stance wording.** The page prints "voted no" / "abstained"; reasons are left to the speaker's own words in the report, which are linked, not summarised.
9. **A republished report** (new content digest) replaces everything read from the previous copy of that sitting, for all dossiers, and says which other dossiers must be re-imported.

## Risks / Trade-offs

- Two legislators with identical full names in one legislature would be one Member → not known to occur in legislature 55; would surface as a "name printed twice" parse error if both voted.
- Paragraph numbers are positions in one snapshot; a republished report renumbers them → decisions and links are rebuilt from the manifest on import, and guards stop a link that no longer fits.
- Hand votes and unanimous adoptions without a vote marker are not read as decisions.
