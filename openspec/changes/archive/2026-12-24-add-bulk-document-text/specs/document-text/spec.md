## MODIFIED Requirements

### Requirement: Refuse unusable PDFs
An import from a case file SHALL stop, keeping the snapshot and changing no record of the case, when the file is not a PDF, cannot be read, exceeds the page limit, or has no text layer. The bulk text step SHALL in the same situations keep the snapshot, store nothing for that document, report it, and go on with the next document.

#### Scenario: Scanned document
- **WHEN** a PDF has pages but no text
- **THEN** import stops with an error saying there is no text layer

## ADDED Requirements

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
