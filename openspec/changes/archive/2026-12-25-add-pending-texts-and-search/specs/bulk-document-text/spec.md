# Spec Delta

## ADDED Requirements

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
With the scope `main` the command SHALL print, before the first request, how many documents are to be obtained, how many of them need a request, how many are in the archive, how many are listed over the size limit and how many have no file, and the estimated duration of the requests. A limit given with this scope SHALL be the largest number of requests of the run; documents that need no request SHALL not count towards it, and reaching it SHALL not be an error.

#### Scenario: Limit of two
- **WHEN** five main documents need a request and the limit is 2
- **THEN** two requests are made, the run says the limit was reached, and a second run requests the next two
