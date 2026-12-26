# Spec Delta

## MODIFIED Requirements

### Requirement: A changed page is written, its texts are read and its versions found
When the records read in a fetched page differ from the dossier's stored rows, the refresh SHALL store the page as a new snapshot and write the dossier's records through the same code as a page import, one dossier per transaction. It SHALL then obtain and read the documents that print a version of the dossier's text (the main document and each adopted text, under the rule of the bulk text step) that hold no text yet, and the versions found by software SHALL be rebuilt. For a dossier that lists no adopted text it SHALL obtain and read the dossier's main document when that document holds no text, so that a bill that has just appeared can be read and found by the search; the stored text SHALL be recorded as a "text stored" event and indexed for the search as any stored text, and a main document that holds a text SHALL NOT be requested. After those it SHALL obtain the dossier's amendment sheets that hold no text yet and read their amendments, under the rules of the bulk amendment step, within the same budget of requests; the stored text of a sheet SHALL be recorded as a "text stored" event, and a sheet the budget did not reach SHALL be obtained by a later run. A main document the budget did not reach or whose request failed SHALL be obtained by a later run, before that run asks for new numbers, and a failed or unreadable answer SHALL be reported as for any other text. When the code that counts changed paragraphs per dossier is installed, the refresh SHALL run it for each dossier right after it wrote that dossier's page and texts, and otherwise SHALL say in the run's record that the step is not installed. A run SHALL first, without a request, make the counts that earlier runs owe: for the dossiers written by runs of the legislature that did not complete since the last one that did, and for a dossier whose count failed and whose review item is still open.

#### Scenario: Adopted text newly listed
- **WHEN** a stored dossier's page now also lists an adopted text
- **THEN** the page is written, the main document and the adopted text are requested and their text stored, and the dossier has versions found by software

#### Scenario: Run interrupted after a write
- **WHEN** a run writes the changed page of a dossier with two versions and is interrupted while it asks for the next dossier
- **THEN** the changed paragraphs of the first dossier are counted

#### Scenario: Count owed by a run that did not finish
- **WHEN** a run was interrupted between writing a dossier and counting it, and the next run finds the page unchanged
- **THEN** the next run counts that dossier

#### Scenario: Amendment sheet newly listed
- **WHEN** a stored dossier's page now also lists an amendment sheet
- **THEN** the sheet is requested, its text stored and its amendments read with the origin "software", an event records the stored text, and no review item is opened

#### Scenario: Budget ends before the sheet
- **WHEN** the budget of requests is used up before the newly listed sheet
- **THEN** the sheet is not requested in that run and is requested by the next

#### Scenario: Bill that has just appeared
- **WHEN** a run finds a number that was not stored, whose page lists a main document and no adopted text
- **THEN** the page is written, the main document is requested right after it, its text is stored and indexed for the search, and an event records the stored text

#### Scenario: Main document already read
- **WHEN** the changed page of a dossier without an adopted text is written and its main document holds a text
- **THEN** the main document is not requested

#### Scenario: Budget ends before the main document
- **WHEN** the budget of requests is used up by the page of a new bill
- **THEN** its main document is not requested in that run, the run's record counts it as not reached, and the next run requests it first

#### Scenario: Main document cannot be obtained
- **WHEN** the request for the main document of a new bill fails, or the answer is not a PDF
- **THEN** the dossier's page stays written, a review item reports the document, and the run's record says a step failed
