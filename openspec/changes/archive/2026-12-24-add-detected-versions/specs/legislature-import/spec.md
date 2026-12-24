## MODIFIED Requirements

### Requirement: A dossier built by an editor is never touched
The bulk import SHALL skip a dossier that has a case file, that holds editor-declared text versions, votes, statements or speeches, or of which any earlier import read a source other than the dossier page. It SHALL repeat this check inside the transaction that writes, and write nothing when it fails there. A text stored by the bulk text command, or a version found by software, SHALL NOT by itself protect a dossier: its page is still refreshed, its texts are kept and its detected versions are rebuilt.

#### Scenario: Curated dossier
- **WHEN** the range contains a dossier with editor-declared text versions
- **THEN** no request is made for it and its records are unchanged

#### Scenario: Bulk dossier with texts
- **WHEN** the range contains a dossier whose texts came from the bulk text command
- **THEN** its page is read again and its texts and detected versions are still there
