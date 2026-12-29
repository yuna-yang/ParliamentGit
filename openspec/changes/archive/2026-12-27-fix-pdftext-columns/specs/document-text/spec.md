# Spec Delta

## ADDED Requirements

### Requirement: Columns measured against the page's own text
The extractor SHALL measure the gutters between columns against the page's own text, in em (the median height of its
words) and in word spaces, never against a fixed width. A gutter of a page SHALL be a strip at least half an em wide
that at least four lines leave free and where the text after it starts at one x, or the text before it ends at one x,
to within 0.15 em, or through which a drawn vertical rule runs. A band of one to three lines SHALL take the page's
gutters, and one of its own only when two of its lines line up beside it, or, when it takes no gutter of the page,
when the space is at least two em wide. The lines of a band that run through a gutter SHALL be read as full-width
lines, and the rest of the band read again; each column SHALL be searched for sub-columns. A list mark SHALL stay with
its text. The language of each column SHALL be determined as before.

#### Scenario: A gutter narrower than the word spaces of its lines
- **WHEN** a page prints two justified columns 6 pt apart, whose lines have word spaces of 7.9 to 20 pt
- **THEN** each column is a block of its own, labelled with its language

#### Scenario: Justified prose with a river of wide spaces
- **WHEN** a paragraph of justified prose has wide spaces near one place on four or five of its lines, drifting from
  line to line
- **THEN** it is stored as one block of one column

#### Scenario: A heading wrapped over two lines
- **WHEN** a band of two lines has a 9 pt space in the middle of one of them and the page's gutter elsewhere
- **THEN** the band is cut at the page's gutter only

#### Scenario: A line that runs close to the gutter
- **WHEN** the longest lines of a ragged left column end 6 pt before the right column
- **THEN** they are split at the gutter, not read as full-width lines

#### Scenario: Sub-columns inside a column
- **WHEN** a form prints a question across its column and under it the answers "a." and "b." side by side
- **THEN** the question is one block and the two answers are two columns

#### Scenario: A list mark and its text
- **WHEN** a numbered or bulleted list sets each mark ("1.", "b)", "III.", "001:", "002 :", "-") apart from its text
- **THEN** each mark stays with its text in one block

#### Scenario: Footnote numbers
- **WHEN** the notes at the foot of a page set each number apart from its note
- **THEN** the numbers stand in a column of their own beside the notes, as before

#### Scenario: A drawn rule and two lines
- **WHEN** a page has only two lines of text in two languages and a rule drawn down its middle
- **THEN** the two languages are two columns

#### Scenario: Justified lines alone above a dense table
- **WHEN** each line of two justified language columns is a band of its own, because a table below with rows closer
  together sets the page's line pitch
- **THEN** each line is split at the gutter into its two languages

#### Scenario: Rows of answers between questions
- **WHEN** a form prints questions across the page, each followed by one row of two answers "a." and "b."
- **THEN** each question is one block of one column and each answer is a column of its own

#### Scenario: Signatures side by side in each language
- **WHEN** a short band in two language columns prints two signatures on one line of each, two em or more apart
- **THEN** each signature is a column of its own

### Requirement: Tables read row by row
A band one of whose columns holds at least two figures, making up at least half of its cells, SHALL be stored as one
block of one column, read row by row, the cells of a row separated by a tab. A figure SHALL be a cell of at most three
words. Turned tables SHALL go through the same steps. A band whose columns hold words SHALL stay columns.

#### Scenario: A table of figures
- **WHEN** a page prints a table of labels beside three columns of amounts aligned on their right edge
- **THEN** one block is stored whose lines are the rows, each cell separated by a tab

#### Scenario: Two columns of names
- **WHEN** a page prints a list of names in two columns
- **THEN** two columns are stored

#### Scenario: Lines listing codes
- **WHEN** an amendment in two languages lists numeric codes, four or more to a line
- **THEN** two columns of prose are stored, not a table
