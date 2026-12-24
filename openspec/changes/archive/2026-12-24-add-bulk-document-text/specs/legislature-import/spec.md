## MODIFIED Requirements

### Requirement: A dossier built by an editor is never touched
The bulk import SHALL skip a dossier that has a case file, that holds text versions, votes, statements or speeches, or of which any earlier import read a source other than the dossier page. It SHALL repeat this check inside the transaction that writes, and write nothing when it fails there. A text stored by the bulk text command SHALL NOT by itself protect a dossier: its page is still refreshed and its texts are kept.

#### Scenario: Curated dossier
- **WHEN** the range contains a dossier with text versions
- **THEN** no request is made for it and its records are unchanged

#### Scenario: Bulk dossier with texts
- **WHEN** the range contains a dossier whose texts came from the bulk text command
- **THEN** its page is read again and its texts are still there

## ADDED Requirements

### Requirement: Bulk reading opens no review items
An import of a dossier page by the bulk import SHALL NOT open review items.

#### Scenario: Reference to a document that was not fetched
- **WHEN** a stored text refers to a document whose text is not held and the dossier's page is refreshed in bulk
- **THEN** no review item is opened and the document's page still lists the reference as not opened
