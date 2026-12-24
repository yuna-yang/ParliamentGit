# document-xml Specification

## Purpose
TBD - created by archiving change add-xml-reader. Update Purpose after archive.

## Requirements

### Requirement: Schema-valid project XML
For every document whose text is imported, the system SHALL build an XML document that records pages, bands, columns, blocks with their anchors and languages, lines, the source address and the source digest, and SHALL store it only if it is valid against the project schema.

#### Scenario: Invalid XML
- **WHEN** the built XML does not follow the schema
- **THEN** the import stops naming the document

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

### Requirement: Safe processing
XML parsing SHALL NOT resolve entities, load DTDs or use the network, and the XSLT transform SHALL run without file or network access.

#### Scenario: External entity
- **WHEN** XML containing an external entity is parsed
- **THEN** the entity is not expanded

### Requirement: XML is available
The system SHALL serve the stored XML of a document at a stable address and answer "not found" when the document has no imported text.

#### Scenario: Download
- **WHEN** a reader requests the XML of a document with imported text
- **THEN** valid XML is returned with an XML content type
