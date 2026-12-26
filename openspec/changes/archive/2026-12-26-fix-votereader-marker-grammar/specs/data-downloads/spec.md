## MODIFIED Requirements

### Requirement: A file of the votes read in bulk
The system SHALL offer a CSV file with one row per question put to a vote read in bulk from a plenary report, read or not: legislature, sitting, date, number of the vote, its form, whether it was read and the reason when not, its status ("annulled" when the report states the vote annulled, which then has no counts and no ballot row), the question, agenda heading and result as printed, what was voted on with the printed words it was read from, the dossier numbers and references as printed and where they were printed, the counts printed with the list and at the vote, counts per language group where printed, printed remarks, the anchor in the official file, the reader's version, the origin "software", and the URL and digest of the stored report. A vote without any question in the body SHALL have one row. The ballots file SHALL hold the ballots of the votes read in bulk as well as those of case files, joined to the votes file by legislature, sitting and vote, and SHALL be produced without building a model object per row. The file of roll calls SHALL keep to the case files.

#### Scenario: Result applied to a further question
- **WHEN** two questions were put to one vote, the second by applying its result
- **THEN** the votes file has two rows with the same counts, the second marked as carried over

#### Scenario: Vote not read
- **WHEN** a vote was stored as not read
- **THEN** its row says so with the reason, its counts with the list are empty where none is printed, and the ballots file has no row for it
