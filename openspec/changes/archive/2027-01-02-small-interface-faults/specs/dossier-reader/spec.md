## ADDED Requirements

### Requirement: The header can be skipped
Every page SHALL start with a link to its main content, visible when it has the focus. A comparison SHALL also have one to the compared text.

#### Scenario: Keyboard
- **WHEN** the reader presses Tab on a page just opened and follows the first link
- **THEN** the next Tab reaches the first control of the main content

### Requirement: Removed and added words stand apart
Where an addition follows a removal directly, a gap SHALL separate them, and both SHALL stay marked by more than colour. Tick boxes and radio buttons SHALL be at least 24 CSS pixels wide and high.

#### Scenario: A replaced word
- **WHEN** "het" is replaced by "zijn"
- **THEN** the two words do not read as one
