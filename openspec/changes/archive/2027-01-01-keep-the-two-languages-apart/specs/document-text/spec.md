## ADDED Requirements

### Requirement: The gutter between the two languages of a page
A page has a gutter between its two languages where the lines that show this gutter and no other have text in one language
before it and in another after it. A label, its figures and the translated label of a table SHALL NOT show such a gutter.

#### Scenario: A table with labels in two languages
- **WHEN** each row has a Dutch label, a figure and the French label
- **THEN** the figure stays in the row of its label

### Requirement: Whole lines on each side of that gutter are two columns
Where whole lines stand on both sides of the gutter between the two languages, beside each other or beside the rule drawn in
it, and none runs through it, the extractor SHALL store the sides as two columns, also when no single line has words on both
sides. Signs without letters or figures are no lines here.

#### Scenario: Headings a few points apart
- **WHEN** "VERANTWOORDING" stands in the left half and "JUSTIFICATION" 8 pt lower in the right half of a sheet
- **THEN** each is stored in a block of its own

#### Scenario: One line under the other
- **WHEN** no rule is drawn beside a short line on the left and the next one, wholly below it, on the right
- **THEN** they are no two columns

### Requirement: The same table in two languages is two tables
Where the drawn rule between the two languages of a page runs from above a table to below it, and most of its rows with figures
have the same figures on both sides, with text before them on both sides or on neither, the extractor SHALL store a table for
each side. A table that runs across the page
SHALL stay one, also where that rule goes through it.

#### Scenario: Years and amounts in both halves
- **WHEN** both halves print the same six years with the same amounts
- **THEN** two tables of two columns are stored

#### Scenario: A table across the page
- **WHEN** a table has a Dutch label, seven years and a French label on each row
- **THEN** each row is stored whole

#### Scenario: The same amount for every year
- **WHEN** such a table has six years with one amount, and the rule between the languages runs through it
- **THEN** each row is stored whole

### Requirement: Equal stretched lines are one piece of evidence
Lines with the same words whose spaces are stretched to fill the column SHALL count once when the page is searched for
columns. Equal lines whose spaces are not stretched, the rows of a form, SHALL count each.

#### Scenario: A sentence under each rate
- **WHEN** the same justified line is printed under five headings
- **THEN** it is stored whole each time

#### Scenario: A form
- **WHEN** a form prints "Advies", "Ja" and "Neen" on five rows
- **THEN** it has three columns
