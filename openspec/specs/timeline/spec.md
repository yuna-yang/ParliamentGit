# timeline Specification

## Purpose
TBD - created by archiving change add-timeline-and-case-b. Update Purpose after archive.

## Requirements

### Requirement: One dated list per dossier
The system SHALL show, in date order, the milestones, documents and procedure calendar entries of the dossier page and the votes and statements read from plenary reports, each entry naming the record it comes from and linking to the stored passage or document where one exists.

#### Scenario: Plenary vote in the list
- **WHEN** a roll-call vote linked by an editor to an amendment was read from a report
- **THEN** the list shows it on the sitting's date with the counts, and links to the paragraph of the report

### Requirement: Records are not merged
Entries from different records SHALL stay separate even when they carry the same date, and the page SHALL say so.

#### Scenario: Two records, one day
- **WHEN** the dossier page lists the Chamber vote on the day a plenary report records the vote
- **THEN** both entries appear under that day

### Requirement: Stable order within a day
Plenary entries SHALL be ordered by date, then sitting number, then paragraph, on the timeline, on the votes page and in the export alike.

#### Scenario: Two sittings on one day
- **WHEN** an afternoon sitting and an evening sitting of the same date both hold votes of the dossier
- **THEN** the afternoon sitting's entries come first everywhere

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

### Requirement: Votes read by software give their day
The timeline SHALL hold one entry for each day on which a vote read by software prints the dossier's number, saying that software read it, with a link to the votes page.

#### Scenario: A dossier no editor prepared
- **WHEN** the report of a sitting prints a vote on the dossier and only software read it
- **THEN** the day of the sitting has an entry under Plenary that leads to the votes page
