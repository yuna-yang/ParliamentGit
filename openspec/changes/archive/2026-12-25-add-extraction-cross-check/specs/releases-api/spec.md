## ADDED Requirements

### Requirement: The working copy carries the cross-checks
The JSON answer for the working copy of a dossier SHALL hold a list `cross_checks` with, per stored cross-check of the dossier, the check, the document, the language, the verdict, the summary, the size of the difference, the methods with their versions, answers, reasons and shared inputs, and when the row was made. The list SHALL be empty until the cross-check command has run. A release SHALL NOT hold it: the rows are remade whenever the command runs.

#### Scenario: Before and after the command
- **WHEN** the working copy of a dossier is requested before and after `cross_check` ran
- **THEN** `cross_checks` is first an empty list and then holds one entry per stored row

#### Scenario: Release
- **WHEN** a release of the dossier is made
- **THEN** its content has no `cross_checks`
