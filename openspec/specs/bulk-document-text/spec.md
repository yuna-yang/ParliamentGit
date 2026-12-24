# bulk-document-text Specification

## Purpose
Give dossiers read in bulk the text of the documents that print a version of the bill (the main document and each adopted text), fetched politely and stored one document at a time, without an editor.

## Requirements

### Requirement: Version documents of bulk dossiers get their text
A command SHALL, for each dossier of a legislature that has no case-file records and lists at least one adopted text, obtain the PDF of each Chamber document that is the main document or an adopted text, extract its text with the same extractor as case imports, and store the text and the XML of the dossier's texts. It SHALL use one fetch policy for the whole run. It SHALL NOT request documents of dossiers without an adopted text, other kinds of documents, or Senate documents.

#### Scenario: Bill with an adopted text
- **WHEN** a dossier lists a bill (001), an amendment sheet (002) and an adopted text (003)
- **THEN** documents 001 and 003 are requested and their text can be read on the site, and 002 is not requested

#### Scenario: Bill that never moved
- **WHEN** a dossier lists only its main document
- **THEN** no request is made for it

### Requirement: One document at a time
Each document SHALL be stored in its own transaction. A document whose PDF cannot be read as text SHALL be reported with its code and reason, its bytes kept as evidence, and the other documents of the dossier SHALL still be stored.

#### Scenario: Scanned PDF among the versions
- **WHEN** the adopted text of a dossier has no text layer
- **THEN** the main document's text is stored and the adopted text is reported as unreadable

#### Scenario: Failure after the text was written
- **WHEN** the XML of a document cannot be built after its new text was written
- **THEN** the earlier text of that document is still there and the document is reported as unreadable

### Requirement: Archived documents are not requested again
A document that holds a text made by the current extractor from its current address SHALL be skipped. When the archive holds a PDF for the document's address, the text SHALL be extracted from the archive without a request. An archived answer that is not a PDF SHALL NOT be reused: the address is requested again. An archived PDF that cannot be read SHALL be requested again only when the operator asks for it.

#### Scenario: Second run
- **WHEN** the command is run again
- **THEN** no request is made for documents stored by the first run

#### Scenario: New extractor version
- **WHEN** the extractor version changed since a text was stored
- **THEN** the text is rebuilt from the archived PDF and no request is made

#### Scenario: Damaged download
- **WHEN** an archived PDF cannot be read and the command is run with the option to ask again
- **THEN** the address is requested once more and the new answer is used

### Requirement: Documents listed over the size limit are not requested
A document the dossier page lists as larger than the fetch limit SHALL NOT be requested and SHALL be reported as too large, which is not an error.

#### Scenario: Budget volume
- **WHEN** the page lists a document of 30,000 kB and the limit is 8 MB
- **THEN** no request is made for it and it is counted as too large

### Requirement: The run stops by itself
The run SHALL stop after a set number, each counted in a row of requests, of failed requests and of answers that are not PDF files; zero disables a rule. A PDF that cannot be read as text SHALL NOT count towards either. The run SHALL end with a report on Ctrl-C and on a lost database connection, wherever in the run they happen.

#### Scenario: Site answers with a maintenance page
- **WHEN** every request is answered with a page that is not a PDF
- **THEN** the run stops after the limit

#### Scenario: A row of scanned documents
- **WHEN** ten documents in a row are PDF files without a text layer
- **THEN** each is reported as unreadable and the run goes on

### Requirement: Log and exit status
The command SHALL write one line per document to a log file, including for a stored document how many of its references to other documents cannot be opened. It SHALL exit with an error when any request failed, any answer was not a PDF, any PDF was unreadable, or the run was ended by a stop rule, Ctrl-C or a lost database connection. Reaching the dossier limit given by the operator SHALL NOT be an error.

#### Scenario: Sample run
- **WHEN** the command is run with a limit of 50 dossiers and every document is stored
- **THEN** it says the limit was reached and exits without error

### Requirement: Case-file dossiers are left alone
The command SHALL skip a dossier that has a case file or holds records from one, SHALL check again before each document, and SHALL repeat the check inside the transaction that writes, after locking the dossier.

#### Scenario: Curated dossier
- **WHEN** the legislature contains a dossier with a case file
- **THEN** no request is made for its documents

#### Scenario: Editor's import lands mid-dossier
- **WHEN** an import from a case file arrives while the first document is being downloaded
- **THEN** nothing is written for that document and the dossier's other documents are not requested
