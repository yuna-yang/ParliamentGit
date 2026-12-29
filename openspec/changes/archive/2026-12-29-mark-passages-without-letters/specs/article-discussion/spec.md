## ADDED Requirements

### Requirement: A passage shows what could not be read
A passage whose blocks include a not-text block of its language, or of none, outside the page margins SHALL show it in its place as not read, with the reason, on the passage page, in the change inspector and in the API (empty `text`, the reason under `not_read`), never as words of the document. A vote sentence SHALL NOT be carried on from one block to another across a not-text block of its language, or of none, outside the page margins.

#### Scenario: A coded paragraph in a commentary
- **WHEN** a paragraph under an article heading could not be read
- **THEN** the passage page says so in its place and shows none of the reason as printed words

#### Scenario: A sentence cut by a gap
- **WHEN** a sentence is left open at the end of a block and a not-text block follows
- **THEN** the sentence is not joined with the block after the gap
