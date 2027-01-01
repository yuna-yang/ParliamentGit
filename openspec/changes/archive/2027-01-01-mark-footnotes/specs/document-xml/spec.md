## ADDED Requirements

### Requirement: The XML names footnotes
The XML of a document SHALL give a footnote as a `block` element with `role="footnote"`, with its anchor, lines and
references as any block, and the page rendered from it SHALL print it smaller and say "footnote" in the title of its anchor.

#### Scenario: The document page
- **WHEN** a stored text holds a Dutch footnote
- **THEN** its paragraph is marked as a footnote and its anchor says "Dutch, footnote"
