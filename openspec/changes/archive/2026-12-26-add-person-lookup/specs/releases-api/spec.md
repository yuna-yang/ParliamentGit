## ADDED Requirements

### Requirement: The lists give the outcome of each printed name
The list of a dossier's amendments SHALL give, beside the unchanged `signed_printed`, a list `signatories` with, for each signature line, the text, the outcome, the person's key (null when none), the method version, the origin and the reason; all null when the names were not matched yet. The list of the ballots of a vote SHALL give for each ballot `person` with the same fields, null when the names were not matched yet. The outcomes of one page SHALL be read in one query. The frozen release JSON SHALL NOT carry them.

#### Scenario: Ambiguous name under a vote
- **WHEN** the ballots of a vote are listed and "Sample" fits two persons
- **THEN** its entry has `person.status` "ambiguous", `person.key` null and the reason naming both persons
