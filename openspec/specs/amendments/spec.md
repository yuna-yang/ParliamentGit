# amendments Specification

## Purpose
TBD - created by archiving change add-amendments-and-review. Update Purpose after archive.

## Requirements

### Requirement: One record per printed amendment
For every document the dossier page lists as an amendment sheet and whose text was imported, the system SHALL store each numbered amendment with its number, the sponsor wording of each language as printed, and its parts per language (provision targeted, amending instruction, proposed text, justification), each part carrying the anchor of the text block it was read from.

#### Scenario: Sheet with two amendments
- **WHEN** a sheet prints amendment 1 and amendment 2 by different members
- **THEN** two amendments are stored, each with its own sponsor and text in French and Dutch

### Requirement: Withdrawal is recorded as printed and never shown as rejection
A withdrawal marker in an amendment heading SHALL be stored as printed. The reader SHALL describe such an amendment as withdrawn and not voted on, and SHALL NOT describe it as rejected.

#### Scenario: Marker in the heading
- **WHEN** a heading ends with "(retiré)" and its Dutch counterpart with "(ingetrokken)"
- **THEN** both markers are stored and the page says the amendment was withdrawn by its sponsor

### Requirement: Narrow sponsor link
A sponsor named in a heading SHALL be linked to an author listed for that sheet only when exactly one listed author's family name equals the printed name. Otherwise no link SHALL be made and a review item SHALL be opened.

#### Scenario: Name not among the listed authors
- **WHEN** the heading names a member the dossier page does not list for the sheet
- **THEN** the amendment is stored without a link and a review item names the sponsor

### Requirement: Tabling is not voting
The amendments page SHALL state that tabling an amendment does not show how anyone voted, and SHALL NOT use wording that attributes support or opposition.

#### Scenario: Page wording
- **WHEN** a reader opens the amendments page
- **THEN** the statement is shown and no sponsor is described as supporting or opposing anything

### Requirement: Amendment expectations
The case check SHALL verify amendments declared in the manifest (document, number, and optionally sponsor, withdrawal marker, target and a passage of the proposed text) and report every mismatch.

#### Scenario: Wrong passage
- **WHEN** the expected passage is not in the proposed text
- **THEN** the check fails naming the amendment
