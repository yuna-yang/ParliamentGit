## ADDED Requirements

### Requirement: An amendment with an unread passage is not read
An amendment of which a column is open when a not-text block is met SHALL be marked as not read, with the reason and the block's anchor. A not-text block before the first amendment heading SHALL be noted for the sheet. A not-text block of a page margin is a header or footer and SHALL be left out, as a readable one is.

#### Scenario: A coded paragraph in the proposed text
- **WHEN** a not-text block stands between the lines of an amendment
- **THEN** the amendment is listed as not read and none of the reason is part of its text
