## ADDED Requirements

### Requirement: Coverage counts the discussion of the articles
The coverage figures of the overview and of the coverage command SHALL include: dossiers with a passage read from the commentary, from the opinion and from a committee report; committee reports listed for compared dossiers, stored and read, and refused; passages, and of them those listed only; vote sentences; and per language the reworded or removed paragraphs counted by the reading command and how many of them have a passage beside them. Each SHALL say that it was read by software and checked by no editor.

#### Scenario: One report listed
- **WHEN** a compared dossier lists one committee report whose text is not stored
- **THEN** the figure of reports listed is 1 and that of reports stored is 0
