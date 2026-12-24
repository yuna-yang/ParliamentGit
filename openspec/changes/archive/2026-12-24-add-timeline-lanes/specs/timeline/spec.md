## ADDED Requirements

### Requirement: Entries stand in the lane of their place
The timeline SHALL show one row per day and one column per place: dossier and documents, committee, plenary, Senate, and other procedure. A procedure-calendar line SHALL be placed by the stage name printed for it (Dutch or French): a name mentioning the Senate under Senate, a name beginning with the word for committee under committee, a name beginning with the word for plenary under plenary, and any other name under other procedure. Votes and statements from plenary reports SHALL stand under plenary and Senate documents under Senate. Columns without entries SHALL NOT be shown, and every entry SHALL appear exactly once.

#### Scenario: Senate committee
- **WHEN** the printed stage name is "COMMISSIE SENAAT"
- **THEN** the line stands under Senate

#### Scenario: Unknown stage name
- **WHEN** the printed stage name mentions neither committee, plenary nor Senate
- **THEN** the line stands under other procedure

#### Scenario: Narrow screen
- **WHEN** the page is narrower than the table needs
- **THEN** the entries are listed per day and each carries the name of its place
