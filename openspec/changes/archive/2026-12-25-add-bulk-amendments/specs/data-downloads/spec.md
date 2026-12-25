## MODIFIED Requirements

### Requirement: One CSV per table
The system SHALL offer, by GET only, a CSV file for dossiers, documents, text versions, amendments, roll calls and ballots, and for the paragraphs of one dossier named in the address. Each file SHALL be UTF-8 with a header row and ISO dates, SHALL be produced as a stream without holding the table in memory, and SHALL carry on every row the official URL and the digest of the stored copy the row was read from. The amendments file SHALL have one row per amendment found on a sheet whose text is stored, read or not, with its heading and signature lines as printed, its target, instruction, proposed wording and justification per language, the reason when it was not read (its text columns then empty), the reader's version and the origin.

#### Scenario: Documents
- **WHEN** the documents file is requested
- **THEN** the first line is the header and each following line is one document with the URL and digest of the dossier page that lists it

#### Scenario: Paragraphs need a dossier
- **WHEN** the paragraphs file is requested without a dossier, or with a parameter the file does not take
- **THEN** the answer is "bad request" with an explanation; an unknown dossier is "not found"

#### Scenario: Dossier value with a line end
- **WHEN** the dossier value is a code followed by a line end or any other character
- **THEN** the answer is "bad request", and the file name in an answer is always made from the stored code

#### Scenario: Amendments read by software
- **WHEN** the amendments file holds an amendment read in bulk and one that was not read
- **THEN** both rows have origin "software" and the URL and digest of the sheet's PDF, and the second has its reason and no text
