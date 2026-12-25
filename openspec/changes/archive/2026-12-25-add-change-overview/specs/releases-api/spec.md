# Spec Delta

## ADDED Requirements

### Requirement: The JSON carries the stored change counts
The export of a dossier SHALL list its current stored change counts: language, the two versions compared, the four counts and how many of the reworded differ only in their article number, whether the text is the same by statement, the reason when it could not be counted, and the versions of the code that counted. A dossier without current counts SHALL have an empty list.

#### Scenario: Counted dossier
- **WHEN** the JSON of a dossier with stored counts is requested
- **THEN** it holds one entry per language with the counts and the keys of the two versions
