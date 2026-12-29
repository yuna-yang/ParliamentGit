## ADDED Requirements

### Requirement: What could not be read is said beside a comparison
Not-text blocks SHALL NOT be compared. When either version holds one in the compared language or in none, outside the page margins, the comparison SHALL say that not all of it could be read, naming per version the pages concerned, and SHALL NOT say without qualification that no difference was found. Counts of paragraphs shown with it SHALL be worded as counts of what could be read, saying that a difference may come from what could not be read and that a paragraph shown as added or removed may stand in a passage that could not be read; the detail of one change SHALL say the same.

#### Scenario: Equal readable text and an unread passage
- **WHEN** the readable paragraphs of two versions are equal and one of them holds a not-text block
- **THEN** the page says no difference was found in what could be read, and links to the passage that was not

#### Scenario: A paragraph that could not be read in one version
- **WHEN** a paragraph readable in one version is in a passage that could not be read in the other
- **THEN** the counts are given as of what could be read, and the page says the paragraph shown as removed or added may stand in that passage
