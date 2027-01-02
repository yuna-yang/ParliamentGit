## ADDED Requirements

### Requirement: A legislature that is not stored is refused
The start page SHALL refuse as a bad request a legislature of which no dossier is stored, and SHALL NOT show the unfiltered list for it. An empty value SHALL mean every legislature.

#### Scenario: Unknown legislature
- **WHEN** the address asks for legislature 57 and no such dossier is stored
- **THEN** the request is refused
