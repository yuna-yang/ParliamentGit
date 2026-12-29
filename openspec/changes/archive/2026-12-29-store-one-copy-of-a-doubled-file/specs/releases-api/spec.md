## ADDED Requirements

### Requirement: The JSON and release pages say that a second copy is not stored
For a text that leaves out a second copy, the JSON and a new release SHALL give the page the second copy starts on and the note, and the release page SHALL show it. A text stored whole SHALL be given as before, so that what was frozen before is unchanged.

#### Scenario: A doubled file
- **WHEN** a document's text leaves out a second copy from page 4
- **THEN** its entry holds that page and the note

#### Scenario: A whole text
- **WHEN** a document's text is stored whole
- **THEN** its entry holds neither
