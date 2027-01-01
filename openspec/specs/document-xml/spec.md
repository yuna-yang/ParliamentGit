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
A printed reference to a numbered document, with a page ("(DOC 55 3719/001, p. 3)") or to the document as a whole ("(DOC 55 3469/004)"), SHALL be marked in the XML with one of the statuses resolved, not imported, no such page, or other dossier. References to the same dossier that cannot be opened SHALL open a review item when the dossier is imported from a case file. For a dossier read in bulk the status SHALL be stored and shown on the document's page and no review item SHALL be opened.

#### Scenario: Pointer to another document of the dossier
- **WHEN** a text says the adopted text is identical to "(DOC 55 3719/001, p. 3)" and document 001 has at least three imported pages
- **THEN** the reference is stored as resolved

#### Scenario: Page beyond the document
- **WHEN** the reference names a page the imported document does not have, in a dossier imported from a case file
- **THEN** the status is "no such page" and a review item is opened

#### Scenario: Whole document
- **WHEN** a text refers to "(DOC 55 3469/004)" and the text of document 004 is imported
- **THEN** the reference is stored as resolved without a page and links to the document

#### Scenario: Bulk dossier refers to a report that was not fetched
- **WHEN** the adopted text of a dossier read in bulk refers to the committee report, whose text is not held
- **THEN** the status is "not imported", the document's page says the reference cannot be opened, and no review item is opened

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

### Requirement: A passage that could not be read stands as such
The XML of a document SHALL give a not-text block as a `not-read` element with the block's anchor and the reason, in its column and reading order, with `margin="yes"` when it is of a page margin, and the page rendered from it SHALL show it as a passage that could not be read, with its reason and page; an area of a margin SHALL be named as lines of the page's top or bottom margin, not as a passage of the text. It SHALL NOT be given a citation link.

#### Scenario: The document page
- **WHEN** a stored text holds a not-text block
- **THEN** the page shows "This passage could not be read" with the reason, and offers no citation of it

### Requirement: The XML of a doubled file names the second copy
The XML of a text that leaves out a second copy SHALL hold the stored pages only and name on its root the page the second copy starts on.

#### Scenario: A doubled file
- **WHEN** a text stored 3 pages of a file whose second copy starts on page 4
- **THEN** the XML says 3 pages, holds pages 1 to 3 and names page 4

### Requirement: The XML names footnotes
The XML of a document SHALL give a footnote as a `block` element with `role="footnote"`, with its anchor, lines and
references as any block, and the page rendered from it SHALL print it smaller and say "footnote" in the title of its anchor.

#### Scenario: The document page
- **WHEN** a stored text holds a Dutch footnote
- **THEN** its paragraph is marked as a footnote and its anchor says "Dutch, footnote"
