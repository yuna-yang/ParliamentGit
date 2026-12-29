## ADDED Requirements

### Requirement: The documents file names a second copy
The documents table SHALL give, in a column of its own, the page a second copy of the document starts on in the PDF when the stored text leaves it out, and SHALL leave it empty otherwise; its page count SHALL be the pages stored.

#### Scenario: A doubled file
- **WHEN** a document's text leaves out a second copy from page 4
- **THEN** the row says 3 pages and 4 in that column
