## ADDED Requirements

### Requirement: The paragraph table names footnotes
In the paragraph table the column `role` SHALL be `footnote` for a note at the foot of a column, with its text in `text`.

#### Scenario: A note
- **WHEN** a dossier's paragraph table holds a footnote
- **THEN** its `role` is "footnote" and its `text` holds the note
