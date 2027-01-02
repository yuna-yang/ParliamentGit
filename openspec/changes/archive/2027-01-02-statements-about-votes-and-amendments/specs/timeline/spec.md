## ADDED Requirements
### Requirement: Votes read by software give their day
The timeline SHALL hold one entry for each day on which a vote read by software prints the dossier's number, saying that software read it, with a link to the votes page.

#### Scenario: A dossier no editor prepared
- **WHEN** the report of a sitting prints a vote on the dossier and only software read it
- **THEN** the day of the sitting has an entry under Plenary that leads to the votes page
