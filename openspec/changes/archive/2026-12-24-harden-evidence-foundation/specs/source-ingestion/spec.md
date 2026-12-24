## MODIFIED Requirements

### Requirement: Immutable source snapshots
The system SHALL store each obtained source as a snapshot holding its URL, kind, retrieval time, SHA-256 digest of the raw bytes, a content digest computed after removing per-request noise, content type, declared encoding, byte length, and whether the application fetched it or an editor supplied a copy. For an editor-supplied copy the retrieval time SHALL be the one stated in the manifest. A snapshot SHALL never be modified or deleted through the application, including by bulk operations, and on PostgreSQL the database SHALL refuse such changes. A source whose content digest is unchanged SHALL not create a new snapshot; changed content SHALL create a new snapshot while the earlier one stays. Archived bytes SHALL be verified against their digest whenever they are read back. The parser versions used SHALL be recorded per import run.

#### Scenario: Re-import unchanged
- **WHEN** the same manifest and file are imported twice
- **THEN** exactly one snapshot exists and no dossier or document rows are duplicated

#### Scenario: Only the server's per-request script differs
- **WHEN** a page is obtained again and differs only in the trailing script the server injects
- **THEN** the existing snapshot is reused

#### Scenario: Source changed
- **WHEN** the dossier page content differs at a later import
- **THEN** a second snapshot is stored, the first remains, and documents reflect the newer snapshot

#### Scenario: Bulk change attempted
- **WHEN** code attempts a bulk update or delete of snapshots
- **THEN** the operation is refused and the rows are unchanged

#### Scenario: Archive file altered
- **WHEN** an archived file no longer matches its digest
- **THEN** reading it fails with an error and the import stops

## ADDED Requirements

### Requirement: Complete pages only
The system SHALL refuse a response whose length differs from the length the server declared, and SHALL refuse a dossier page that lacks its closing "Chronologisch overzicht" link. Existing records SHALL be left unchanged.

#### Scenario: Page cut off mid-way
- **WHEN** a dossier page ends before its closing link
- **THEN** import stops with an error saying the page is truncated and no document is removed

### Requirement: Nothing printed is dropped
The parser SHALL keep rows it does not recognise under their printed label, SHALL join repeated labels rather than overwrite, SHALL record linked documents, SHALL keep the full printed code of every document including Senate documents, SHALL read sub-documents that have no PDF link, and SHALL keep an author entry whole when name and party cannot be told apart. It SHALL read the dated lines of the procedure calendar with their stage and organ.

#### Scenario: Senate document
- **WHEN** the page lists Senate document 55S0481001 after the Chamber documents
- **THEN** it is stored under that code and none of its rows is attached to a Chamber document

#### Scenario: Unknown row
- **WHEN** a row carries a label the parser does not know
- **THEN** its text is stored under that label

### Requirement: All-or-nothing case import
The system SHALL obtain and parse every source of a case before writing any dossier record, and SHALL write all records of the case in one transaction.

#### Scenario: Second source fails
- **WHEN** one source of a case cannot be parsed
- **THEN** no dossier record changes, and the snapshots already obtained are kept as evidence

### Requirement: Strict manifest
The manifest SHALL be rejected when it contains an unknown key, when an offline file has no retrieval time, when it does not name exactly one dossier page, or when the dossier number has leading zeros. The case check SHALL fail when the manifest declares no expectation.

#### Scenario: Misspelt expectation
- **WHEN** the manifest contains an expectation key the system does not know
- **THEN** it is rejected naming the key

### Requirement: Honest and bounded fetching
Live retrieval SHALL refuse non-default ports and malformed URLs, SHALL space requests across all host names of the same site, SHALL stop a download that exceeds a wall-clock limit, and SHALL send a user agent that makes no claim the code does not implement.

#### Scenario: Host aliases
- **WHEN** two requests go to www.dekamer.be and www.lachambre.be
- **THEN** the second waits the minimum interval after the first
