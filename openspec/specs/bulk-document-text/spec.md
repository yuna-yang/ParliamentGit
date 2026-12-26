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

### Requirement: Main documents of every dossier on request
With the scope `main`, the text step SHALL obtain the Chamber main document of every dossier of the legislature that has no case-file records and whose main document holds no text made by the current extractor from its current address, whether or not the dossier lists an adopted text, under the same rules as the default scope: archive before a request, one fetch policy for the run, the size limit, one document per transaction, the stop rules, the log, and an error exit when a document could not be read. It SHALL request no other document. Without the option the step SHALL behave as before.

#### Scenario: Bill that never moved
- **WHEN** a dossier lists only its main document and the step runs with the scope `main`
- **THEN** the main document is requested and its text can be read and searched on the site

#### Scenario: Default scope
- **WHEN** the step runs without the option
- **THEN** no request is made for a dossier without an adopted text

#### Scenario: Second run
- **WHEN** the step runs again with the scope `main`
- **THEN** no request is made for main documents stored by the first run

### Requirement: The most useful texts first
With the scope `main` the documents SHALL be gone through in this order, read from the type label printed for the main document: bills (labels starting with WETSONTWERP, WETSVOORSTEL or OVERGEZONDEN ONTWERP), then other proposals (other labels starting with VOORSTEL), then all other documents; inside each group the dossier with the highest number first.

#### Scenario: A report and a bill
- **WHEN** dossier 5 has a report as main document and dossier 3 a bill
- **THEN** the bill of dossier 3 is requested before the report of dossier 5

### Requirement: The run is announced and bounded
With the scope `main` the command SHALL print, before the first request, how many documents are to be obtained, how many of them need a request, how many are in the archive, how many are listed over the size limit and how many have no file, and the estimated duration of the requests. A limit given with this scope SHALL be the largest number of requests of the run; documents that need no request SHALL not count towards it, and reaching it SHALL not be an error. A document is counted as in the archive only when the last answer kept for its address is a PDF: an answer that was something else (a maintenance page, a block) is kept as evidence and asked for again, so it SHALL be counted among the requests. When the run is told to ask again for archived documents that cannot be read, the command SHALL say that each document in the archive may add a request and SHALL count them in the number of requests and the duration it announces for the run. The number of documents gone through SHALL be counted as the run goes, so that a run ended by a stop rule or an interruption reports how far it came.

#### Scenario: Limit of two
- **WHEN** five main documents need a request and the limit is 2
- **THEN** two requests are made, the run says the limit was reached, and a second run requests the next two

#### Scenario: Run after answers that were not PDF files
- **WHEN** an earlier run kept a maintenance page as the answer for two main documents
- **THEN** the next run announces two requests for them and none as read from the archive

#### Scenario: Refetch of an unreadable archived document
- **WHEN** one main document is in the archive as a PDF that cannot be read and the run is told to ask again for such documents
- **THEN** the announcement says at most one request for this run, and one request is made

#### Scenario: Run stopped by failures
- **WHEN** a run is stopped after two requests in a row failed
- **THEN** it reports two documents gone through

### Requirement: A rebuild from the archive only
With `--archive-only`, for either scope, the bulk text step SHALL make no request. A document whose last kept answer
is a PDF SHALL be read from the archive. A document that would need a request SHALL be counted as waiting for a run
that may ask the site and SHALL be left as it is. Such a document SHALL NOT be logged, SHALL NOT be an error and
SHALL NOT be reported as stopped by the limit. The command SHALL print the number of waiting documents. The switch
SHALL be refused together with the option to ask again for unreadable archived documents.

#### Scenario: Documents never obtained
- **WHEN** three version documents hold no text and have no copy in the archive, and the command runs with `--archive-only`
- **THEN** no request is made, nothing is written, and the command reports 3 waiting documents and ends without error

#### Scenario: New extractor version
- **WHEN** the extractor version changed and every version document has a PDF in the archive
- **THEN** every text is made again from the archive and no request is made

#### Scenario: A kept answer that is not a PDF
- **WHEN** the last kept answer for a document is a maintenance page
- **THEN** that document is counted as waiting and is not requested

### Requirement: The plan of the text step can be printed without a request
With `--dry-run`, for either scope, the command SHALL print how many documents are to be obtained and how many are
already current. It SHALL also print how many would be requested from the site, how many are in the archive, how
many are listed over the size limit and how many have no file, and the estimated duration of the requests. It SHALL
make no request and write nothing. For the scope `adopted` the count SHALL follow the run: the same dossiers in the
same order, the same dossiers with a case file left alone, and the same limit of dossiers. With `--archive-only` the
number to be requested SHALL equal the number of documents a run with the switch leaves waiting, and the command
SHALL say that none of them is requested.

#### Scenario: Dry run before a rebuild
- **WHEN** three documents have a PDF in the archive and three have no copy, and the command runs with `--archive-only --dry-run`
- **THEN** it prints 3 to be requested and 3 in the archive and writes nothing, and the run that follows reads 3 and leaves 3 waiting
