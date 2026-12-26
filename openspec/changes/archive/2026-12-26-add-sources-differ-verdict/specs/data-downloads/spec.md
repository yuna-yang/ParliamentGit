## MODIFIED Requirements

### Requirement: A file of cross-checks
The system SHALL offer `/downloads/cross_checks.csv`, by GET only and made from the same definition as its data dictionary, with one row per stored cross-check: the dossier, the check, the document or language it is about, the verdict (for the rules check, which has one source, "holds", "broken" or "unanswered" and never "agree"; "conflict" where the sources differ), how many methods answered (for the rules check: how many rules could be tested), the summary, the reason class of a row that is not comparable, the values each source prints for a row whose sources differ (as JSON in one cell), the size of the difference, every method's name, version, answer, reason and shared input as JSON in one cell, when the row was made, origin "software", and the official URL and digest of the stored copy the row is about (the PDF of its document, or the dossier page for a row about the dossier as a whole).

#### Scenario: A row about a document
- **WHEN** the file holds the start-and-end check of a main document
- **THEN** the row names the dossier and the document, gives the verdict and the answers of all methods, and carries the URL and digest of the document's PDF

#### Scenario: A row about the dossier
- **WHEN** the file holds the rules check of a dossier page
- **THEN** the document cell is empty, the source is the dossier page, and the verdict is "holds" or "broken", not "agree"

#### Scenario: A row that is not comparable
- **WHEN** the file holds a row of a document that only points to another
- **THEN** its verdict is "unanswered" and its reason class "pointer", and its printed values are empty
