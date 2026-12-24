# document-text Specification

## Purpose
TBD - created by archiving change add-document-text. Update Purpose after archive.

## Requirements

### Requirement: PDF text as positioned blocks
The system SHALL extract the text of a document PDF into blocks that record page, position, column, reading order, a language label and an anchor unique within that PDF snapshot. Text of side-by-side columns SHALL NOT be interleaved. Page headers and footers SHALL be kept apart from body text.

#### Scenario: Two languages side by side
- **WHEN** a page prints French on the left and Dutch on the right
- **THEN** the French and Dutch paragraphs are stored as separate blocks labelled with their language

#### Scenario: Three columns
- **WHEN** a page prints French, Dutch and German columns
- **THEN** three columns are stored, each with its own language

### Requirement: No guessed language
A block whose language cannot be determined from its words or from its column SHALL be labelled as not determined.

#### Scenario: A signature line
- **WHEN** a centred line holds only a person's name
- **THEN** its language is recorded as not determined

### Requirement: Refuse unusable PDFs
An import from a case file SHALL stop, keeping the snapshot and changing no record of the case, when the file is not a PDF, cannot be read, exceeds the page limit, or has no text layer. The bulk text step SHALL in the same situations keep the snapshot, store nothing for that document, report it, and go on with the next document.

#### Scenario: Scanned document
- **WHEN** a PDF has pages but no text
- **THEN** import stops with an error saying there is no text layer

### Requirement: PDF belongs to a listed document
A PDF source SHALL name the document number it belongs to, and import SHALL stop when the dossier page does not list that document or lists it under a different address.

#### Scenario: Wrong address
- **WHEN** the manifest gives a PDF address that differs from the one on the dossier page
- **THEN** import stops and no record of the case changes

### Requirement: Passage expectations
The case check SHALL verify passages declared in the manifest against the extracted text of the named document, optionally restricted to a page and a language, and SHALL report each passage that is not found.

#### Scenario: Passage in the wrong column
- **WHEN** an expected Dutch passage was extracted into the French column
- **THEN** the check fails naming the passage, page and language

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

### Requirement: No control characters in stored text
The extractor SHALL remove from the extracted words the control characters that XML 1.0 cannot hold, including NUL, so that the same text is stored on every database.

#### Scenario: Font maps a glyph to NUL
- **WHEN** a PDF's font maps a glyph to U+0000
- **THEN** the stored block text does not contain it

### Requirement: A case file is the whole list of a dossier's texts
An import from a case file SHALL remove the text of any document of the dossier that the case file does not name as a PDF source, so that the records do not depend on what the bulk text step stored before.

#### Scenario: Bulk dossier taken over by an editor
- **WHEN** the bulk text step stored documents 001, 004 and 005 and a case file naming only the PDF of 001 is imported
- **THEN** only document 001 has a text
