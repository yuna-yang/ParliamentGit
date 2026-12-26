## ADDED Requirements

### Requirement: The dossier overview says what the other program methods found
The dossier overview SHALL show, under the counts of changed paragraphs, the same line as the comparison page about where each version located by software starts and ends, with the same wording and link. A dossier without a version located by software shows no such line.

#### Scenario: Dossier with versions found by software
- **WHEN** the overview of a dossier whose versions were found by software is opened after the cross-checks were made
- **THEN** it shows per version document what the program methods say and links to their answers side by side

#### Scenario: Dossier kept in a case file
- **WHEN** the versions of a dossier were declared by an editor
- **THEN** no line is shown
