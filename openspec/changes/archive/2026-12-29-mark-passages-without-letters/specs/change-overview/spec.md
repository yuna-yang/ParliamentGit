## ADDED Requirements

### Requirement: A version that was not wholly read is not counted
When a compared version holds, in the compared language or in none and outside the page margins, a not-text block, the counts of changed paragraphs SHALL NOT be stored for it; the reason SHALL say which version could not be wholly read. Versions that are the same text by statement stay a true zero.

#### Scenario: An unread passage in one version
- **WHEN** the latest version holds a passage that could not be read
- **THEN** the dossier's counts are "not counted" with that reason
