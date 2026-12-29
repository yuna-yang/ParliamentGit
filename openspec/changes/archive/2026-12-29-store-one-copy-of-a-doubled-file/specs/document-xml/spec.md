## ADDED Requirements

### Requirement: The XML of a doubled file names the second copy
The XML of a text that leaves out a second copy SHALL hold the stored pages only and name on its root the page the second copy starts on.

#### Scenario: A doubled file
- **WHEN** a text stored 3 pages of a file whose second copy starts on page 4
- **THEN** the XML says 3 pages, holds pages 1 to 3 and names page 4
