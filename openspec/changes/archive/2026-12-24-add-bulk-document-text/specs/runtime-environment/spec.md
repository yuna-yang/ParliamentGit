## ADDED Requirements

### Requirement: Writers on SQLite wait for each other
On SQLite a transaction SHALL take the write lock when it begins, so that two import commands running at once wait for each other instead of one failing with "database is locked".

#### Scenario: Page import and text step at once
- **WHEN** the bulk page import and the bulk text step run at the same time on one SQLite file
- **THEN** neither stops with a database error
