## ADDED Requirements

### Requirement: The paragraph table keeps unread passages apart
In the paragraph table a not-text block SHALL have an empty `text` and its reason in the column `not_read`; the column SHALL be empty for every other block. The column `page_margin` SHALL be `yes` for a not-text block of a page's top or bottom margin, a header or footer and no passage of the text, and empty for every other block.

#### Scenario: A coded passage
- **WHEN** a dossier's paragraph table holds a not-text block
- **THEN** its `text` is empty and `not_read` gives the reason

#### Scenario: A coded page number
- **WHEN** the table holds a not-text block of a page margin
- **THEN** its `page_margin` is `yes`
