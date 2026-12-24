## ADDED Requirements

### Requirement: Index and calendar
The system SHALL list imported dossiers on the start page and SHALL show, on a dossier's overview, the procedure calendar lines as printed with their dates.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** every imported dossier is listed with a link to its overview

### Requirement: Honest provenance wording
The overview SHALL say whether the source was fetched by the application or supplied as a copy by an editor, and on which date it was taken from the official site.

#### Scenario: Editor-supplied copy
- **WHEN** the dossier page was imported from a local file
- **THEN** the overview says it is a copy supplied by an editor and gives the manifest's retrieval date
