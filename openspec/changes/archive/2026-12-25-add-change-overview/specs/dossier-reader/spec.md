# Spec Delta

## ADDED Requirements

### Requirement: The list of dossiers filters by what the dossier page prints
The start page SHALL also filter by the status printed on the dossier page (the exact list of labels, or none printed), by the type label printed for the main document, and by which milestone dates are present (submission, Chamber vote, law, Gazette publication). It SHALL say which of these filters is applied and keep them across pages. A filter value it does not know SHALL be refused as a bad request.

#### Scenario: Status and type
- **WHEN** a reader opens the list for status HANGEND KAMER and type WETSVOORSTEL - KAMER
- **THEN** only dossiers printed with exactly that status and that main-document type are listed, and the page says so

#### Scenario: No status printed
- **WHEN** a reader opens the list for dossiers without a printed status
- **THEN** only dossiers whose page prints no status are listed

#### Scenario: Unknown milestone
- **WHEN** the address asks for a milestone the page does not know
- **THEN** the request is refused as a bad request

### Requirement: The start page leads to the overview of a legislature
The start page SHALL link to the overview of every legislature that holds dossiers.

#### Scenario: One legislature stored
- **WHEN** dossiers of legislature 56 are stored
- **THEN** the start page links to the overview of legislature 56

### Requirement: The dossier's pages show its change counts
The overview of a dossier and its comparison page SHALL show the stored paragraph counts of its earliest and latest version when the dossier has at least two versions, and SHALL say so when no count is stored.

#### Scenario: Counts not stored yet
- **WHEN** a dossier has two versions and the counting command has not run
- **THEN** both pages say that the paragraphs have not been counted yet
