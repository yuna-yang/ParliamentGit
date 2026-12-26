## MODIFIED Requirements

### Requirement: The page states what is searched
Every search page, with or without results, SHALL state first, with numbers computed from the database, how many dossiers have stored text out of how many are stored, and that documents other than the stored main documents and adopted texts (amendments, reports, opinions of the Council of State published as a document of their own) are not searched. When the text of amendment sheets is stored (by the bulk amendment step, by the scheduled refresh or for a dossier an editor prepared), the statement SHALL say how many of the amendment sheets the dossier pages list are searched, SHALL NOT say that amendments are not searched, and SHALL say how many amendment sheets are not searched as long as there are any. When the text of committee reports is stored (by the bulk report step or for a dossier an editor prepared), the statement SHALL say in the same way how many of the committee reports the dossier pages list are searched and how many are not. When texts of other documents are stored for dossiers an editor prepared, the statement SHALL count them as searched, apart from the amendment sheets and the committee reports, and SHALL except them from what it says is not searched.

#### Scenario: Small coverage
- **WHEN** 2 of 3 stored dossiers have stored text
- **THEN** the page says that the text of 2 of 3 dossiers is searched and that other documents are not

#### Scenario: Report of a dossier an editor prepared
- **WHEN** the text of a committee report of a dossier an editor prepared is stored
- **THEN** the statement counts it among the committee reports searched and not among the other documents

#### Scenario: Another document of a dossier an editor prepared
- **WHEN** the text of an opinion of the Council of State listed as a document of its own is stored
- **THEN** the statement counts one other document as searched and says that other documents are not searched except that one

#### Scenario: Amendment sheets read in part
- **WHEN** the text of 1 of the 2 amendment sheets the dossier pages list is stored
- **THEN** the statement says that 1 of the 2 amendment sheets is searched and names the other 1 among what is not searched

## ADDED Requirements

### Requirement: A passage from a committee report is labelled
A passage from a document that the dossier page lists as a committee report SHALL show the document's type as printed and a label saying that it is a committee report, what was said and voted in committee and not the text of the bill, with a link to the dossier's Discussion page.

#### Scenario: Word of a report
- **WHEN** a reader searches a word that stands in a stored committee report
- **THEN** the passage carries the committee-report label
