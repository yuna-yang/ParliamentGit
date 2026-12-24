## MODIFIED Requirements

### Requirement: Curated manifest
The system SHALL import only sources named in a case manifest that identifies jurisdiction, chamber, legislature, dossier number and, per source, its URL or local file, language and kind; the dossier page of a number given to the bulk import; or a document address printed on a stored dossier page, for the bulk text step. The manifest SHALL be rejected with a message naming the invalid field when a required field is missing or malformed.

#### Scenario: Valid manifest
- **WHEN** a manifest names dossier 55K3719 with one fiche source in Dutch
- **THEN** it is accepted and its sources are listed for import

#### Scenario: Missing field
- **WHEN** a manifest has no dossier number
- **THEN** import stops before any fetch or write and the error names the missing field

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

## ADDED Requirements

### Requirement: An oversize response is a distinct refusal
The fetcher SHALL raise a distinguishable error when a response is, or declares itself, larger than the limit, so that a caller can tell it from a failed request.

#### Scenario: Declared length over the limit
- **WHEN** the server declares a length above the limit
- **THEN** the error raised is the oversize kind and no body is read
