## ADDED Requirements

### Requirement: Type too small to read is no text
A letter SHALL be left out when its type, the font size as scaled on the page, is smaller than 1 point and its box is smaller than 2 points in both directions. A small sign in type of ordinary size SHALL be stored. In a Type 3 font, which has a scale of its own, the height its glyphs can have SHALL count instead of the type size.

#### Scenario: A digit in half-point type
- **WHEN** a page prints a digit in type of half a point beside a line in type of 10 points
- **THEN** the line is stored and the digit is not

#### Scenario: A full stop
- **WHEN** a sentence in type of 10 points ends in a full stop whose ink is smaller than 1 point
- **THEN** the full stop is stored

## REMOVED Requirements

### Requirement: A line too low to be seen
**Reason**: such letters are no longer stored, so there is no line to place.
**Migration**: none; the text is read again when the extractor's version changes.
