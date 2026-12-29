## ADDED Requirements

### Requirement: What could not be read is said beside a comparison
Not-text blocks SHALL NOT be compared. When either version holds one, the comparison SHALL say that not all of it could be read, naming per version the pages concerned, and SHALL NOT say without qualification that no difference was found.

#### Scenario: Equal readable text and an unread passage
- **WHEN** the readable paragraphs of two versions are equal and one of them holds a not-text block
- **THEN** the page says no difference was found in what could be read, and links to the passage that was not
