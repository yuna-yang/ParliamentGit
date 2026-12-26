## MODIFIED Requirements

### Requirement: The working copy carries the cross-checks
The JSON answer for the working copy of a dossier SHALL hold a list `cross_checks` with, per stored cross-check of the dossier, the check, the document, the language, the verdict, the summary, the reason class of a row that is not comparable (`reason_class`, otherwise empty), the values each source prints for a row whose sources differ (`printed`, otherwise an empty list), the size of the difference, the methods with their versions, answers, reasons and shared inputs, and when the row was made. The list SHALL be empty until the cross-check command has run. A release SHALL NOT hold it: the rows are remade whenever the command runs.

#### Scenario: Before and after the command
- **WHEN** the working copy of a dossier is requested before and after `cross_check` ran
- **THEN** `cross_checks` is first an empty list and then holds one entry per stored row

#### Scenario: Release
- **WHEN** a release of the dossier is made
- **THEN** its content has no `cross_checks`

#### Scenario: A row that is not comparable
- **WHEN** a stored row is not comparable because the document only points to another
- **THEN** its entry has `reason_class` "pointer" and an empty `printed`
