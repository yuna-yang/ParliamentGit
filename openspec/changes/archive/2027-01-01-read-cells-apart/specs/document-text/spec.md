## ADDED Requirements

### Requirement: A drawn rule parts the words on its two sides
The extractor SHALL part two words of a line between which a drawn upright rule stands that a reader sees in print: a line,
the side of a box, or any thin straight part of a path that draws a whole grid, also where a cell's ground covers half of its
thickness. A rule under an opaque shape or in the colour of its ground SHALL part nothing, nor SHALL a sign as short as a letter
drawn as a line.

#### Scenario: A table row alone among prose
- **WHEN** one row of two cells with a rule between them stands above a paragraph
- **THEN** each cell is a line of its own and the paragraph stays whole

#### Scenario: A rule that is not seen
- **WHEN** a page draws a middle line and paints a white sheet over it
- **THEN** no line of text is cut there

### Requirement: Rows between drawn rules are a band of their own
Where drawn rules part words in some lines of a band that no gutter of that band parts, the extractor SHALL read those lines as
a band of their own, with the rules and the gutters of the band that still part its words.

#### Scenario: A table between two columns of text
- **WHEN** the row of a ruled table with eight cells stands between paragraphs in two columns
- **THEN** each cell is stored apart and the two columns of text stay as they are

### Requirement: A gutter that many lines show holds in few lines
A gutter that at least eight lines of a page show SHALL hold in a short paragraph whose words leave it free, unless its word
spaces are as wide. A few long labels that reach into such a gutter, a quarter of its lines at most, SHALL NOT hide it from the other lines; on fewer
than eight lines they do, since the spaces of stretched prose meet by chance.

#### Scenario: A label as long as its column is wide
- **WHEN** a form prints labels and answers in two columns and one label ends 5 pt before its answer
- **THEN** that label and its answer are two cells like the others

#### Scenario: The last word of a stretched line
- **WHEN** a justified line of prose has a word where a column of the table below begins
- **THEN** the line stays whole

### Requirement: One cell beside a justified column
A word or short text beside a column of at least four lines that end at one place SHALL be a column of its own, where the space
before it stands out from the word spaces of its line.

#### Scenario: A note beside an article
- **WHEN** "Opgeheven" stands beside the first of five justified lines
- **THEN** it is not joined to that line

### Requirement: A list mark goes with the text it marks
A list mark alone in its column, or set apart behind the text before it, SHALL be stored with the text in the next column, and so
SHALL a bullet or an arrow alone in its cell. A dash, a percent sign, the sign of a currency and an abbreviation in brackets
are no such marks. A mark SHALL NOT pass a drawn rule, nor SHALL a letter or number leave a column that holds texts too.

#### Scenario: A table of signs
- **WHEN** a table without rules holds "Geen", "a)" and "II." in its middle column
- **THEN** each stays in its cell

#### Scenario: Two answers side by side
- **WHEN** a form prints "a." with its answer and, beside it, "b." set apart before a second answer
- **THEN** the second answer is stored as "b." followed by its text

### Requirement: The last lines of a text go on in its columns
Lines that are too few to show a gutter SHALL take one that the page before showed between two columns aligned on both its
edges, with text and not list marks or numbers on its left, when no line runs through it, each line with words on both sides touches one of its edges or stands
out there, and at least one fills both columns. Two lines that by themselves fill two columns, one of them with a space at
least twice as wide as those beside it, SHALL be two columns.

#### Scenario: Two lines left of a text in two languages
- **WHEN** a page begins with the last two lines of a text that the page before prints in two columns
- **THEN** each column is a block of its own

#### Scenario: Prose after a page of columns
- **WHEN** a page in two columns is followed by a page of full-width justified lines
- **THEN** those lines stay whole
