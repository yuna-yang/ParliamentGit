## ADDED Requirements

### Requirement: A stored line may stand as one printed row
The check "pdf-text" SHALL let a stored line stand when its words follow each other on one printed row at the place of its
block, read from PDFium's own boxes, also when the file draws them in another order or sideways. A row SHALL NOT go on
over the start of a column: a rule drawn in the gap, or a strip that stays free through four printed rows whose words
right of it begin at one place. Numbers and signs of one or two letters keep the label beside them.

#### Scenario: Words drawn out of order
- **WHEN** a file draws the last words of a line before its first words
- **THEN** the stored line that joins them stands

#### Scenario: Two columns
- **WHEN** a stored line joins the words of two columns with a rule or a free strip between them
- **THEN** it does not stand

### Requirement: Lines cut too often are counted
Two stored lines that are neighbours on one printed row SHALL count as one cut when the space between them is at most
1.35 times the median space that the stored text keeps in that row and no column begins there. Page headers and footers SHALL NOT count.

#### Scenario: A stretched line
- **WHEN** a justified line with wide word spaces is stored as two lines
- **THEN** the row disagrees and its detail counts one cut on that page

#### Scenario: A space wider than the others
- **WHEN** two texts stand on one row with a space between them that is wider than every word space of that row
- **THEN** no cut is counted

### Requirement: Word spaces are compared
Where the letters of a stored line of 8 letters or more stand once on the page, the check SHALL count each place where the
stored line runs two printed words together, or cuts one. A space narrower than 0.3 of the height of the word SHALL NOT
count as one between two words, nor one before a raised or lowered sign.

#### Scenario: A figure run together with its label
- **WHEN** a page prints a figure and a label beside each other and the stored line holds them as one word
- **THEN** the row disagrees and its detail counts that place

### Requirement: The language of a column is tested against its words
The body blocks of one language on one half of a page SHALL count as one contradiction when together they hold at least
four common words of the other language and none of their own.

#### Scenario: A quotation
- **WHEN** a Dutch column quotes a French sentence
- **THEN** nothing is counted
