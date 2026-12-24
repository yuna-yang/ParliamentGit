## ADDED Requirements

### Requirement: A member key has a fixed form
The dossier page parser SHALL take the value of `key=` in an author's profile link as the member key only when the whole value is 1 to 20 ASCII letters, digits or underscores; otherwise the author SHALL be stored without a key, never with a part of the value.

#### Scenario: Malformed value
- **WHEN** the link carries `key=06852.5` or a 21-character value
- **THEN** the author is stored without a member key
