# Spec Delta

## Purpose
Turn a curated list of official parliamentary sources into stored, auditable records, without ever overwriting earlier evidence or fetching from places the project has not approved.

## ADDED Requirements

### Requirement: Curated manifest
The system SHALL import only sources named in a case manifest that identifies jurisdiction, chamber, legislature, dossier number and, per source, its URL or local file, language and kind. The manifest SHALL be rejected with a message naming the invalid field when a required field is missing or malformed.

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
The system SHALL store each retrieved source as a snapshot holding canonical URL, retrieval time, SHA-256 digest of the raw bytes, content type, declared encoding and parser version. A snapshot SHALL never be modified or deleted by import. A source whose bytes are unchanged SHALL not create a new snapshot; changed bytes SHALL create a new snapshot while the earlier one stays.

#### Scenario: Re-import unchanged
- **WHEN** the same manifest and file are imported twice
- **THEN** exactly one snapshot exists and no dossier or document rows are duplicated

#### Scenario: Source changed
- **WHEN** the dossier page bytes differ at a later import
- **THEN** a second snapshot is stored, the first remains, and documents reflect the newer snapshot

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
