## MODIFIED Requirements

### Requirement: Marked references
A printed reference to a numbered document, with a page ("(DOC 55 3719/001, p. 3)") or to the document as a whole ("(DOC 55 3469/004)"), SHALL be marked in the XML with one of the statuses resolved, not imported, no such page, or other dossier. References to the same dossier that cannot be opened SHALL open a review item.

#### Scenario: Pointer to another document of the dossier
- **WHEN** a text says the adopted text is identical to "(DOC 55 3719/001, p. 3)" and document 001 has at least three imported pages
- **THEN** the reference is stored as resolved

#### Scenario: Page beyond the document
- **WHEN** the reference names a page the imported document does not have
- **THEN** the status is "no such page" and a review item is opened

#### Scenario: Whole document
- **WHEN** a text refers to "(DOC 55 3469/004)" and the text of document 004 is imported
- **THEN** the reference is stored as resolved without a page and links to the document
