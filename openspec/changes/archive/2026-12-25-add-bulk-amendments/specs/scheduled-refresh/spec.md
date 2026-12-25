## MODIFIED Requirements

### Requirement: A changed page is written, its texts are read and its versions found
When the records read in a fetched page differ from the dossier's stored rows, the refresh SHALL store the page as a new snapshot and write the dossier's records through the same code as a page import, one dossier per transaction. It SHALL then obtain and read the documents that print a version of the dossier's text (the main document and each adopted text, under the rule of the bulk text step) that hold no text yet, and the versions found by software SHALL be rebuilt. After those it SHALL obtain the dossier's amendment sheets that hold no text yet and read their amendments, under the rules of the bulk amendment step, within the same budget of requests; the stored text of a sheet SHALL be recorded as a "text stored" event, and a sheet the budget did not reach SHALL be obtained by a later run. When the code that counts changed paragraphs per dossier is installed, the refresh SHALL run it for each dossier right after it wrote that dossier's page and texts, and otherwise SHALL say in the run's record that the step is not installed. A run SHALL first, without a request, make the counts that earlier runs owe: for the dossiers written by runs of the legislature that did not complete since the last one that did, and for a dossier whose count failed and whose review item is still open.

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
