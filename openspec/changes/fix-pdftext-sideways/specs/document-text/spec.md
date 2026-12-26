# Spec Delta

## ADDED Requirements

### Requirement: Sideways text read in its own direction
The extractor SHALL split the painted letters of a page by how far they are turned: the direction of the baseline in
each letter's matrix, to the nearest quarter turn; a mirrored letter counts as upright. Upright letters SHALL be read
as before. Each set turned 90, 180 or 270 degrees SHALL be read in its own reading frame, where its letters stand upright, by the same
word, line, band, column, paragraph and language steps, every line as body.

#### Scenario: A landscape table printed sideways
- **WHEN** a page prints, turned 90 degrees counter-clockwise, the heading "HET ELECTORAL KIESKANTON" and a table of
  two columns of four rows
- **THEN** the heading is stored as "HET ELECTORAL KIESKANTON", not "NOTNAKSEIK LAROTCELE TEH", and each column of the
  table is a block of its own, its rows in order

#### Scenario: Turned through the text matrix or the current transformation matrix, clockwise or upside down
- **WHEN** the same table is turned with `Tm` or with `cm`, by 90, 180 or 270 degrees
- **THEN** the same blocks are stored, marked with that rotation

#### Scenario: A sideways label in the margin
- **WHEN** a label turned 90 or 270 degrees stands in the margin level with upright body text
- **THEN** the upright blocks are the same as on the page without the label, and the label is a body block of its own
  after them

#### Scenario: Turned text at the side of the sheet
- **WHEN** a turned table has a row within 30 pt of the side of the page, in the margin of its turned frame
- **THEN** that row is stored as body, not as a page header or footer

#### Scenario: Italic and mirrored letters
- **WHEN** a page prints a slanted (italic) line and a mirrored word
- **THEN** both are read with the upright letters, and no block is marked turned

### Requirement: Place and order of sideways blocks
The blocks of a turned set SHALL follow the page's upright blocks, header and footer included, with band numbers
continuing after them. Each SHALL carry its rotation, and its box SHALL be the box of its letters on the page. The
second reading of the cross-check SHALL NOT share these rules.

#### Scenario: The place of a turned block
- **WHEN** a turned line is stored
- **THEN** its box is the box of its letters on the page
