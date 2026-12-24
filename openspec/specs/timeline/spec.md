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
