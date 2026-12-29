## ADDED Requirements

### Requirement: A passage that could not be read stands as such
The XML of a document SHALL give a not-text block as a `not-read` element with the block's anchor and the reason, in its column and reading order, with `margin="yes"` when it is of a page margin, and the page rendered from it SHALL show it as a passage that could not be read, with its reason and page; an area of a margin SHALL be named as lines of the page's top or bottom margin, not as a passage of the text. It SHALL NOT be given a citation link.

#### Scenario: The document page
- **WHEN** a stored text holds a not-text block
- **THEN** the page shows "This passage could not be read" with the reason, and offers no citation of it
