## ADDED Requirements

### Requirement: Rows of letters from their own type
The extractor SHALL put a letter in a row where its top or its foot lies within 0.3 of the height of the type of the row's
own, and never farther than 3 points. Rows SHALL NOT be linked by letters that stand between them. No letter that is printed
SHALL be lost for want of a row.

#### Scenario: Small type in close rows
- **WHEN** a table prints rows 4.6 pt apart in 4 pt type, with figures at a height between them
- **THEN** the words of each row are stored whole

#### Scenario: Raised and lowered signs
- **WHEN** a page prints "artikel12" with the number raised, "1er" or "CO2" in type of 5, 7 or 10 pt
- **THEN** the sign stays part of its word

### Requirement: Letters side by side choose one row
Where letters that stand together at one height fit more than one row, all of them SHALL go to the row with the letter nearest
to them.

#### Scenario: A sign of a taller font
- **WHEN** "l'avant-projet" is set in small capitals with an apostrophe and a hyphen of the text's font
- **THEN** it is stored as "l'avant-projet"

### Requirement: The end of a word from the white around it
A word SHALL end where the white before the next letter exceeds the usual white between the letters around it, in the same
column, by more than 0.04 of the type height where a space is printed there, and 0.15 where none is; where none is, the white
itself SHALL exceed 0.15 too. Where the white around is not even, the tighter side tells it, or else it counts as none.
Figures set apart do not make a line letter-spaced.

#### Scenario: Letter-spaced type
- **WHEN** "begroting van de" is set with 2.2 points after each letter, beside a column set normally
- **THEN** it is stored as three words

#### Scenario: A space printed on a letter
- **WHEN** a font without widths prints its spaces on top of the letters of a word
- **THEN** the word is stored whole

#### Scenario: Figures in narrow columns
- **WHEN** a row holds eight figures of one digit, 9 points apart
- **THEN** they are eight words

### Requirement: One baseline in a phrase
A word SHALL NOT join a line that holds words of its own type size whose feet differ from its own by more than 0.3 of the
type height, where the phrases they belong to run into each other: where less white than 0.6 of the type height is between
them. Words of one baseline with less white between them than one type height are one phrase.

#### Scenario: A text box that begins half a line lower
- **WHEN** a box of text stands close beside another one, 4 points lower in 10 pt type
- **THEN** the lines of the two boxes do not mix

#### Scenario: A table cell a little lower
- **WHEN** an amount stands 4 points lower than its label, in a column of its own
- **THEN** label and amount are one row
