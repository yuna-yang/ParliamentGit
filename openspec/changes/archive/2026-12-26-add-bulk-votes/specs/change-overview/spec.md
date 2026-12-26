## ADDED Requirements

### Requirement: Coverage counts the plenary votes
The coverage figures of a legislature, on the overview page and from the `coverage` command, SHALL also give, computed from the database: the plenary sittings listed, the sittings whose report was read for votes, the reports refused, the votes read by software and not checked by an editor, how many of those are electronic counts, the votes found and not read, the ballots, the questions put to those votes, the questions that print the number of exactly one stored dossier, of more than one, of none that is stored and no number at all, the dossiers for which a vote prints their number, and the roll calls of case files. The overview SHALL link to the list of sittings.

#### Scenario: Same figures
- **WHEN** two sittings were read with five votes read and one not read
- **THEN** the overview and the command print the same figures: 5 read, 1 not read, and the split of the questions by printed number

#### Scenario: A printed number of a dossier that is not stored
- **WHEN** a question prints only the number of a dossier that is not stored
- **THEN** it is counted under "not that of a stored dossier" and under no dossier
