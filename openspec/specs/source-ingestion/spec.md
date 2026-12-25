# source-ingestion Specification

## Purpose
Turn a curated list of official parliamentary sources into stored, auditable records, without ever overwriting earlier evidence or fetching from places the project has not approved.

## Requirements

### Requirement: Curated manifest
The system SHALL import only sources named in a case manifest that identifies jurisdiction, chamber, legislature, dossier number and, per source, its URL or local file, language and kind; the dossier page of a number given to the bulk import; or a document address printed on a stored dossier page, for the bulk text step. The manifest SHALL be rejected with a message naming the invalid field when a required field is missing or malformed.

#### Scenario: Valid manifest
- **WHEN** a manifest names dossier 55K3719 with one fiche source in Dutch
- **THEN** it is accepted and its sources are listed for import

#### Scenario: Missing field
- **WHEN** a manifest has no dossier number
- **THEN** import stops before any fetch or write and the error names the missing field

### Requirement: Allowlisted, bounded fetching
Live retrieval SHALL be limited to hosts on an explicit allowlist (dekamer.be and lachambre.be), SHALL use HTTPS, a timeout, a maximum response size, no more than one request per five seconds per host, and an identifying user agent. Redirects to a host outside the allowlist SHALL be refused.

#### Scenario: Host outside the allowlist
- **WHEN** a manifest source URL points to a host not on the allowlist
- **THEN** the source is refused without a network request and the error names the host

#### Scenario: Oversized response
- **WHEN** a response exceeds the maximum size
- **THEN** the download is aborted, nothing is stored, and the error reports the limit

### Requirement: Immutable source snapshots
The system SHALL store each obtained source as a snapshot holding its URL, kind, retrieval time, SHA-256 digest of the raw bytes, a content digest computed after removing per-request noise, content type, declared encoding, byte length, and whether the application fetched it or an editor supplied a copy. For an editor-supplied copy the retrieval time SHALL be the one stated in the manifest. A snapshot SHALL never be modified or deleted through the application, including by bulk operations, and on PostgreSQL the database SHALL refuse such changes. A source whose content digest is unchanged SHALL not create a new snapshot; changed content SHALL create a new snapshot while the earlier one stays. Archived bytes SHALL be verified against their digest whenever they are read back. The parser versions used SHALL be recorded per import run; a text stored by the bulk text step, which is not an import run, SHALL record its extractor version on the text.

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

### Requirement: Faithful dossier fiche extraction
The system SHALL extract from a Chamber dossier fiche: dossier title, listed milestone dates (submission, Chamber vote, Senate vote, law date, Official Gazette date and number), and for every listed sub-document its number, type label as printed, filing date, distribution date, size, PDF link and listed authors with party and role as printed. Dates SHALL stay distinct fields. Unknown type labels SHALL be preserved as printed. Absent optional dates SHALL be stored as null, and absent optional text as empty text; no default value SHALL be invented.

#### Scenario: Amendment with two authors
- **WHEN** the fiche lists document 004 of type amendment with two authors
- **THEN** both authors are stored on that document with their party and the role "AUTEUR" as printed, and no vote or support is implied

#### Scenario: Malformed fiche
- **WHEN** the page lacks the dossier number or title
- **THEN** import stops with a parse error naming what is missing, and no dossier or document rows change (the snapshot may be kept as failed evidence)

### Requirement: Case verification
The system SHALL provide a check that compares a stored case with expectations declared in its manifest (document count, document numbers with types, specified authors) and fail with a non-zero exit status listing every mismatch.

#### Scenario: Expectation not met
- **WHEN** the manifest expects five documents and four are stored
- **THEN** the check lists the mismatch and exits non-zero

### Requirement: Complete pages only
The system SHALL refuse a response whose length differs from the length the server declared, and SHALL refuse a dossier page that lacks its closing "Chronologisch overzicht" link. Existing records SHALL be left unchanged.

#### Scenario: Page cut off mid-way
- **WHEN** a dossier page ends before its closing link
- **THEN** import stops with an error saying the page is truncated and no document is removed

### Requirement: Nothing printed is dropped
The parser SHALL keep rows it does not recognise under their printed label, SHALL keep a row that prints a value without a label as a printed line of the document it stands under or, in the procedure, under the stage it closes, SHALL join repeated labels rather than overwrite, SHALL record linked documents, SHALL keep the full printed code of every document including Senate documents, SHALL read sub-documents that have no PDF link, and SHALL keep an author entry whole when name and party cannot be told apart. It SHALL read the dated lines of the procedure calendar with their stage and organ.

#### Scenario: Senate document
- **WHEN** the page lists Senate document 55S0481001 after the Chamber documents
- **THEN** it is stored under that code and none of its rows is attached to a Chamber document

#### Scenario: Unknown row
- **WHEN** a row carries a label the parser does not know
- **THEN** its text is stored under that label

#### Scenario: Remark in the row that closes a stage
- **WHEN** the row without a label that closes stage 1 "COMMISSIE KAMER" prints "VOOR ADVIES/POUR AVIS"
- **THEN** that text is stored under the stage's number and name, marked as printed without a label

#### Scenario: Date without a label under a document
- **WHEN** a document's block prints a date in a row without a label and no labelled filing date
- **THEN** the date is kept as a printed line of that document and the document has no filing date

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

### Requirement: A main document printed as not available is accepted without a link
When the dossier page prints "(niet beschikbaar)" for the Chamber's main document and gives no link, the parser SHALL record the document without an address and with that note. A main document with neither a link nor that note SHALL still be refused.

#### Scenario: 56K0004
- **WHEN** the main document row reads "56K0004001 (niet beschikbaar)"
- **THEN** the dossier is imported and the document has no PDF address

### Requirement: A member key has a fixed form
The dossier page parser SHALL take the value of `key=` in an author's profile link as the member key only when the whole value is 1 to 20 ASCII letters, digits or underscores; otherwise the author SHALL be stored without a key, never with a part of the value.

#### Scenario: Malformed value
- **WHEN** the link carries `key=06852.5` or a 21-character value
- **THEN** the author is stored without a member key

### Requirement: An oversize response is a distinct refusal
The fetcher SHALL raise a distinguishable error when a response is, or declares itself, larger than the limit, so that a caller can tell it from a failed request.

#### Scenario: Declared length over the limit
- **WHEN** the server declares a length above the limit
- **THEN** the error raised is the oversize kind and no body is read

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
A header row with an empty label whose whole content is one date SHALL NOT be read as a status. The parser SHALL store that date as the submission date when the page prints no labelled submission date and the date equals the filing date that the same page prints, with its label, for the dossier's own main document. In every other case the parse SHALL stop with an error. A submission date read this way SHALL be stored with a mark that the page prints it without a label, holding the date as printed.

#### Scenario: Report dossier without a status
- **WHEN** the header prints an unlabelled row "09/06/2024" and no other date row, and the main document's filing date is printed as 09/06/2024
- **THEN** the submission date is 9 June 2024, the status is empty, and the dossier is marked as printing its submission date without a label

#### Scenario: Labelled submission date
- **WHEN** the header prints "Indieningsdatum 05/10/2023"
- **THEN** the submission date is 5 October 2023 and no such mark is stored

#### Scenario: The page does not confirm the date
- **WHEN** the header prints an unlabelled row "09/06/2024" and the main document's filing date is printed as 10/06/2024
- **THEN** the parse stops with an error naming both dates

#### Scenario: Labelled and unlabelled date together
- **WHEN** the header prints both a labelled submission date and an unlabelled date row
- **THEN** the parse stops with an error

#### Scenario: Two unlabelled dates
- **WHEN** the header prints two unlabelled date rows
- **THEN** the parse stops with an error
