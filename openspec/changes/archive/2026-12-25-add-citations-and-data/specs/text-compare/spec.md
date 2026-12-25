## ADDED Requirements

### Requirement: The comparison is fully addressable
The address of the comparison page SHALL carry the two versions, the language and, when one is selected, the change (`row`, `change`). Opened as a page, such an address SHALL show the same comparison with that change's detail beside it and the change marked as selected. When a change is selected with HTMX, that address SHALL be put in the address bar.

#### Scenario: Copied link
- **WHEN** a reader opens the comparison address with a row and a change
- **THEN** the page shows the comparison, the detail of that change, and marks the change as the current one

### Requirement: Parameters are never ignored
A parameter name the comparison does not know, or a name given twice, SHALL be refused with "bad request" and an explanation. An unknown version or language, and a change that is not part of the comparison, SHALL answer "not found". An address that names the version of the comparison software SHALL show the selected change only when that version is the running one, and otherwise SHALL say why it is not shown.

#### Scenario: Mistyped parameter
- **WHEN** the address says `form=bill` instead of `from=bill`
- **THEN** the answer is "bad request" naming the parameter, and no comparison is shown

#### Scenario: Other engine version
- **WHEN** an address selects a change and names a comparison software version that is not the running one
- **THEN** the answer is "not found" and says the change numbering may differ
