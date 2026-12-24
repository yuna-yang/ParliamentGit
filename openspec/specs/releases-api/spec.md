# releases-api Specification

## Purpose
TBD - created by archiving change add-releases-and-api. Update Purpose after archive.

## Requirements

### Requirement: Frozen numbered releases
The system SHALL publish a release as a numbered, complete copy of what it states about a dossier, with a digest and a note, and SHALL refuse to change or delete a release.

#### Scenario: Data changes after publication
- **WHEN** the dossier is re-imported or corrected after release 1 was published
- **THEN** the page and JSON of release 1 are unchanged

#### Scenario: Attempt to rewrite
- **WHEN** code tries to update or delete a release
- **THEN** the operation is refused

### Requirement: Publication conditions
Publishing SHALL be refused when the case check fails, when the note is empty, when nothing changed since the dossier's previous release, or when review items are open, unless the editor explicitly allows publishing them as open, in which case the release SHALL list them.

#### Scenario: Open review items
- **WHEN** an editor publishes a case with an open review item without the explicit option
- **THEN** nothing is published and the message says how many items are open

#### Scenario: Nothing changed
- **WHEN** the export is identical to the previous release of the dossier
- **THEN** nothing is published

### Requirement: Permanent release page
Each release SHALL have a permanent page rendered only from its frozen copy, stating its number and date, that it does not change, whether a newer release exists, the documents, amendments and plenary decisions with their sources and digests, and any points that were under review.

#### Scenario: Newer release exists
- **WHEN** a reader opens release 1 after release 2 of the same dossier was published
- **THEN** the page says a newer release exists and links to it

### Requirement: Read-only JSON interface
The system SHALL serve, by GET only, a list of dossiers, the working copy of a dossier marked as changeable, a list of releases, and each release with its digest as ETag and immutable caching. Unknown dossiers or releases SHALL return "not found"; other methods SHALL be refused.

#### Scenario: Conditional request
- **WHEN** a client requests a release with its ETag
- **THEN** the answer is "not modified"

#### Scenario: Write attempt
- **WHEN** a client sends POST to any interface address
- **THEN** the answer is "method not allowed"

### Requirement: Complete conditional answers
A "not modified" answer for a release SHALL carry the ETag, caching and cross-origin headers of the full answer, and SHALL be given for a matching tag in a list, a weak tag, or `*`.

#### Scenario: Weak tag
- **WHEN** a client sends the release's tag in weak form
- **THEN** the answer is "not modified" with the same headers

### Requirement: Release page is safe against its own stored data
The release page SHALL link only to official hosts, as the working pages do, and SHALL show a fallback pointing to the JSON when the stored layout cannot be displayed.

#### Scenario: Unknown layout
- **WHEN** a release's stored data lacks parts the page needs
- **THEN** the page says so and links to the JSON of the release instead of failing

### Requirement: The JSON says who located each text version
Each text version in the working copy and in a release SHALL state its origin (declared by an editor, or detected by software) and, for a detected one, the finder version.

#### Scenario: Working copy of a bulk dossier
- **WHEN** the working copy of a dossier with detected versions is requested
- **THEN** each of its text versions has origin "detected" and names the finder
