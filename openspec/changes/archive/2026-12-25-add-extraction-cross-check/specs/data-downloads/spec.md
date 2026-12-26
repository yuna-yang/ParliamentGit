## ADDED Requirements

### Requirement: A file of cross-checks
The system SHALL offer `/downloads/cross_checks.csv`, by GET only and made from the same definition as its data dictionary, with one row per stored cross-check: the dossier, the check, the document or language it is about, the verdict, how many methods answered, the summary, the size of the difference, every method's name, version, answer, reason and shared input as JSON in one cell, when the row was made, origin "software", and the official URL and digest of the stored copy the row is about (the PDF of its document, or the dossier page for a row about the dossier as a whole).

#### Scenario: A row about a document
- **WHEN** the file holds the start-and-end check of a main document
- **THEN** the row names the dossier and the document, gives the verdict and the answers of all methods, and carries the URL and digest of the document's PDF

#### Scenario: A row about the dossier
- **WHEN** the file holds the rules check of a dossier page
- **THEN** the document cell is empty and the source is the dossier page
