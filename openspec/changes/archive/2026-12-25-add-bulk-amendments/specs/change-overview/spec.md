## MODIFIED Requirements

### Requirement: Overview of a legislature opens with coverage
The system SHALL serve one overview page per legislature that holds dossiers, linked from the start page, opening with figures computed from the database: dossiers stored, dossiers that list an adopted text, dossiers with a comparison, comparisons found by software and not checked by an editor, comparisons with stored counts, amendment sheets listed, amendment sheets read, amendments read, amendments found and not read, and dossiers that have both a comparison and at least one amendment read. It SHALL state prominently that no editor has checked the comparisons found by software.

#### Scenario: Legislature with dossiers
- **WHEN** a reader opens the overview of legislature 56
- **THEN** the coverage figures and the notice come before any table

#### Scenario: Legislature without dossiers
- **WHEN** a reader opens the overview of a legislature of which nothing is stored
- **THEN** the answer is "not found"

#### Scenario: Comparison and amendments together
- **WHEN** one dossier has a comparison and two amendments read, and another has a comparison and only an amendment that was not read
- **THEN** the figure for dossiers with both a comparison and an amendment read is 1
