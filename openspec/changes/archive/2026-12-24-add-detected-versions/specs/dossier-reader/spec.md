## MODIFIED Requirements

### Requirement: The list of dossiers is filtered and paged
The start page SHALL list dossiers newest first (by legislature, then by number as a number), fifty to a page, and SHALL filter by words of the title, by dossier number, by a whole dossier code including its legislature, by legislature, and by whether at least two text versions exist. It SHALL mark dossiers that have at least two text versions, whether an editor declared them or software found them, and say how many dossiers match.

#### Scenario: Code of another legislature
- **WHEN** the query is the code of a dossier that is not stored
- **THEN** no dossier matches, even if the same number exists in another legislature

#### Scenario: Out-of-range page or malformed parameter
- **WHEN** the page or legislature parameter is not a usable number
- **THEN** the page answers normally with the nearest page or without that filter

#### Scenario: One version only
- **WHEN** only one version of a dossier's text was found
- **THEN** the dossier is not marked as compared
