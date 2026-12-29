## ADDED Requirements

### Requirement: Text versions name what could not be read
A text version in a release and in the JSON interface SHALL list under `not_read` the anchor, page and language of each passage of it that could not be read (none for a page header or footer); a version that was read whole SHALL have no such key.

#### Scenario: A release with an unread passage
- **WHEN** a release is made of a dossier whose adopted version holds a not-text block
- **THEN** that version lists it under `not_read` and holds none of the reason in its paragraphs
