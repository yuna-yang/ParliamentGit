# amendments Specification

## Purpose
TBD - created by archiving change add-amendments-and-review. Update Purpose after archive.

## Requirements

### Requirement: One record per printed amendment
For every document the dossier page lists as an amendment sheet and whose text was imported, the system SHALL store each numbered amendment with its number, the sponsor wording of each language as printed, and its parts per language (the lines printed in brackets under the heading, provision targeted, amending instruction, proposed text, justification, footnotes), each part carrying the anchor of the text block it was read from, and the signature lines as printed. The language of a part SHALL follow from the heading of its column ("Nr. N van" Dutch, "N° N de" French), in either column order. When the sheet prints under a heading that the amendment amends another amendment, that number SHALL be stored.

#### Scenario: Sheet with two amendments
- **WHEN** a sheet prints amendment 1 and amendment 2 by different members
- **THEN** two amendments are stored, each with its own sponsor and text in French and Dutch

#### Scenario: Dutch in the left column
- **WHEN** a sheet of legislature 56 prints Dutch left and French right
- **THEN** each part is stored under the language of its column's heading

#### Scenario: Sub-amendment
- **WHEN** the line under a heading reads "(subamendement op amendement nr. 3)" and its French counterpart says the same
- **THEN** the line is stored as printed in both languages and the amendment records that it amends amendment 3

### Requirement: Withdrawal is recorded as printed and never shown as rejection
A withdrawal marker in an amendment heading SHALL be stored as printed. The reader SHALL describe such an amendment as withdrawn and not voted on, and SHALL NOT describe it as rejected.

#### Scenario: Marker in the heading
- **WHEN** a heading ends with "(retiré)" and its Dutch counterpart with "(ingetrokken)"
- **THEN** both markers are stored and the page says the amendment was withdrawn by its sponsor

### Requirement: Narrow sponsor link
A sponsor named in a heading SHALL be linked to an author listed for that sheet only when exactly one listed author's family name equals the printed name. Otherwise no link SHALL be made; for a sheet of a case file a review item SHALL be opened, and for a sheet read in bulk none. A heading that names the government names no member. The page SHALL print the heading and the signature lines as printed and SHALL add no party to a name.

#### Scenario: Name not among the listed authors
- **WHEN** the heading names a member the dossier page does not list for the sheet
- **THEN** the amendment is stored without a link and, for a case file, a review item names the sponsor

#### Scenario: Government amendment
- **WHEN** the heading reads "Nr. 2 van de regering"
- **THEN** no sponsor is stored and the page shows the heading and the minister's signature line as printed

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

### Requirement: The page says who read the amendments and lists what was not read
For a dossier whose amendments were read by software the amendments page SHALL state that, with the reader's version, that no editor checked them and that a paragraph may stand under the wrong heading, and SHALL mark each amendment as read by software. Each amendment SHALL link to the official PDF of its sheet. The page SHALL list every amendment that was not read with its heading as printed, the reason and the official PDF; every sheet from which no amendment could be read, with the reason; every note on a sheet; and every listed sheet whose text is not stored. It SHALL say how many sheets are listed and how many amendments were read and not read.

#### Scenario: Sheet read in part
- **WHEN** a sheet has five amendments read and one not read
- **THEN** five amendments are shown as printed, and the sixth is listed under "Not read" with its reason and a link to the official PDF, without any of its text

#### Scenario: Sheet not imported yet
- **WHEN** a dossier lists a sheet whose text is not stored
- **THEN** the page says so and links to the official PDF

#### Scenario: Case-file dossier
- **WHEN** the amendments of a dossier were read for a case file
- **THEN** the software notice is not shown
