## ADDED Requirements

### Requirement: The headings of an amendment sheet are counted by rules of their own
The check of the amendment numbers SHALL count, in the text of the second reading, the lines that begin with a capital N, a number and somebody who tables an amendment (a title, the government or a name, with or without "van" or "de"), by rules written apart from the amendment reader's, and SHALL leave out signs without a width. Each heading SHALL count for the language of its words, whatever form its "N" has.

#### Scenario: A sign without a width before the preposition
- **WHEN** a line reads "N° 86", a hair space, a sign without a width, "de M. Tester"
- **THEN** it is the French heading of amendment 86

### Requirement: A reference is no heading of an amendment
The check SHALL NOT count a line that begins in lower case, or whose number is followed by a date.

#### Scenario: A reference at the start of a line
- **WHEN** a line reads "n° 10 du Service juridique de la Chambre."
- **THEN** it is not counted

### Requirement: A misprinted heading is named, not counted as a missing amendment
When a page holds two headings with one number in one language the sheet no other heading with that number, and the amendment reader a heading of it in each column, the check SHALL count the second for the other language and SHALL say in the row which heading is printed in one language in both columns.

#### Scenario: One language in both columns
- **WHEN** a page prints "N° 99 de M. Tester" in both columns and the reader has amendment 99
- **THEN** the row agrees and names amendment 99 as printed in French in both columns

#### Scenario: One heading twice in one column
- **WHEN** the French column prints "N° 5" twice and no Dutch heading 5 is found
- **THEN** the row is a disagreement

### Requirement: Two columns with different numbers over one amendment are sources that differ
When the amendment reader refused an amendment because the heading beside its own prints another number, the second reading finds the same two headings on one page, and nothing else keeps the three lists apart, the row SHALL be "the sources differ" with the number, place and readings of each column. In every other case lists that are not the same SHALL be a disagreement.

#### Scenario: Two numbers exchanged
- **WHEN** "Nr. 1" stands beside "N° 2" and "Nr. 2" beside "N° 1"
- **THEN** the row is "the sources differ" with both pairs, not an agreement

#### Scenario: Two numbers over one amendment
- **WHEN** the Dutch column prints "Nr. 48" beside "N° 47" in the French one, the reader refused amendment 48 for it, and amendment 47 stands on the page before
- **THEN** the row is "the sources differ", with 48 for the Dutch column and 47 for the French column

#### Scenario: Two numbers over one amendment and another one missing
- **WHEN** the same sheet also holds a Dutch heading for which no French one is found
- **THEN** the row is a disagreement
