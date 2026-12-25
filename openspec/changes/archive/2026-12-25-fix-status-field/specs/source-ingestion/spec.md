## ADDED Requirements

### Requirement: A status is read only from lines that can be a status
The parser SHALL read the dossier's status from the row of the page header that has no label and no link, one status per printed line, as printed. A line of that row that contains a digit, or no letter, SHALL stop the parse with an error naming the line; a date SHALL never be stored as a status. When the page prints no such row, the status SHALL be empty and no status SHALL be invented.

#### Scenario: Two status lines
- **WHEN** the unlabelled row prints "AANGENOMEN KAMER" and "AANGENOMEN SENAAT" on two lines
- **THEN** both are stored as the status, in that order

#### Scenario: Page without a status row
- **WHEN** the header prints no unlabelled row besides the navigation link
- **THEN** the status is empty

#### Scenario: Unexpected content in the status row
- **WHEN** the unlabelled row prints a status line followed by a line holding a date, or a line with a number in it
- **THEN** the parse stops with an error that quotes the line, and no dossier record changes

### Requirement: A date printed without a label is the submission date only when the page confirms it
A header row with an empty label whose whole content is one date SHALL NOT be read as a status. The parser SHALL store that date as the submission date when the page prints no labelled submission date and the date equals the filing date that the same page prints, with its label, for the dossier's own main document. In every other case the parse SHALL stop with an error.

#### Scenario: Report dossier without a status
- **WHEN** the header prints an unlabelled row "09/06/2024" and no other date row, and the main document's filing date is printed as 09/06/2024
- **THEN** the submission date is 9 June 2024 and the status is empty

#### Scenario: The page does not confirm the date
- **WHEN** the header prints an unlabelled row "09/06/2024" and the main document's filing date is printed as 10/06/2024
- **THEN** the parse stops with an error naming both dates

#### Scenario: Labelled and unlabelled date together
- **WHEN** the header prints both a labelled submission date and an unlabelled date row
- **THEN** the parse stops with an error

#### Scenario: Two unlabelled dates
- **WHEN** the header prints two unlabelled date rows
- **THEN** the parse stops with an error
