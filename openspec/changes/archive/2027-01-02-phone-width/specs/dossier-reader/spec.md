## ADDED Requirements

### Requirement: Pages fit a narrow screen
A page SHALL NOT be wider than the screen at 320 CSS pixels, except that a table that needs more room SHALL scroll in a box of its own. Such a box SHALL have a name, SHALL be reachable with the keyboard and SHALL show at its edge that columns are hidden. The table of change counts SHALL fit without such a box.

#### Scenario: Comparison on a phone
- **WHEN** a reader opens a comparison on a screen 320 pixels wide
- **THEN** the change counts of both languages and the lists that choose the versions are wholly on the screen

#### Scenario: A wide table on a phone
- **WHEN** the table of members is wider than the screen
- **THEN** the table scrolls in its box and the rest of the page does not move sideways

#### Scenario: A language that was not counted
- **WHEN** the counts of one language were not made
- **THEN** the column of that language gives the reason once, beside the counts of the other language
