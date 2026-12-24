# member-pages Specification

## Purpose
TBD - created by archiving change add-member-pages. Update Purpose after archive.

## Requirements

### Requirement: Members are listed from the author lines that carry a Chamber key
The members page SHALL list each distinct member key found on stored author lines once, with the name most often printed, every party printed with it, the number of bills and proposals and the number of all documents the key is printed on, sorted by family name. It SHALL filter by words of a printed name. Authors printed without a key SHALL NOT be listed, and the page SHALL say so and give the number of author lines without a key.

#### Scenario: Government as author
- **WHEN** a document is printed with "Gouvernement/Regering" as author and no link
- **THEN** no member entry exists for it

### Requirement: A member's page shows the documents the member is printed on
The page of a member key SHALL list the documents by kind, newest first with undated documents last, fifty to a page, one row per document with its dossier, code, type label as printed and the member's place or places in the printed list of authors. It SHALL link to the profile on the Chamber's site and state that it is not a full record of the member's work. An unknown or malformed key SHALL answer 404.

#### Scenario: Unknown key
- **WHEN** the address names a key no stored line carries
- **THEN** the answer is 404

#### Scenario: Printed twice on one document
- **WHEN** a member is printed at two places on one document
- **THEN** the document is listed and counted once, with both places

### Requirement: A report is never presented as a bill
A document whose type label contains VERSLAG SHALL be listed and counted as a report, also when it is the main document of its dossier, with the note that the Chamber prints the rapporteur as author.

#### Scenario: Report as main document
- **WHEN** a member is printed on a main document labelled "VERSLAG - KAMER"
- **THEN** it appears under reports and is not counted among the member's bills and proposals

### Requirement: Parties are shown as printed without a claim of membership
Each party text printed with the key SHALL be shown with the number of author lines it is printed on, without dates, and the page SHALL state that the site does not say which party the member belongs to or when that changed.

#### Scenario: Two party texts
- **WHEN** a member's lines print two different parties
- **THEN** both are shown with their number of lines and no dates
