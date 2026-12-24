## MODIFIED Requirements

### Requirement: Document text page
The system SHALL show the extracted text of a document by page with columns side by side, an anchor on every block, a link to the official PDF, and a statement that the PDF is the authority. The page body SHALL be produced from the document's XML by the project's XSLT stylesheet, with all text escaped and without inline styles. A resolved reference to another document SHALL be a link to that page; references that cannot be opened SHALL be listed. A document without imported text SHALL say so.

#### Scenario: Text not imported
- **WHEN** a reader opens a listed document whose PDF was not imported
- **THEN** the page says the text has not been imported and links to the official PDF

#### Scenario: Markup in the text
- **WHEN** the extracted text contains characters that are HTML markup
- **THEN** they are shown as text

#### Scenario: Resolved reference
- **WHEN** the text refers to page 3 of document 001 of the same dossier and that text is imported
- **THEN** the reference is a link to page 3 of document 001
