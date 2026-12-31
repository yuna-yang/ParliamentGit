## ADDED Requirements

### Requirement: The second reader leaves out type too small to read by its own measure
The second reading of a PDF SHALL leave out a letter whose type, by the matrix PDFium gives for its text object, is smaller than 1 point and whose box is smaller than 2 points in both directions, and SHALL count it as left out.

#### Scenario: A digit in half-point type
- **WHEN** a page prints a digit in type of half a point
- **THEN** the second reading does not hold it and counts one letter as tiny
