## ADDED Requirements

### Requirement: The number of a note stands before its own note
Where the notes of a page print their numbers in a column of their own, each number SHALL be stored before the line of the notes it stands level with, also when several notes are stored as one paragraph. A number whose line already opens with the same one SHALL stand alone. Neither the order of the numbers nor how many there are SHALL decide.

#### Scenario: Three notes stored as one paragraph
- **WHEN** the French column prints 1, 2 and 3 apart, level with lines 1, 6 and 11 of one paragraph of notes
- **THEN** the footnote holds "1 ", "2 " and "3 " before those lines and nothing else is changed

#### Scenario: As many numbers as paragraphs, and not one to one
- **WHEN** note 2 is stored as two paragraphs, and note 3 is the last line of the second
- **THEN** 2 stands before the first paragraph and 3 before that last line, and the second paragraph does not open with 3

### Requirement: A number whose note is not shown by its place stands alone
When a number is level with no line of the notes beside it, or with the same line as another number, or when the lines of a paragraph of those notes do not stand as far apart as those of a note, every number of that column beside those notes SHALL be stored as a footnote of its own and be joined to no note.

#### Scenario: A number between two lines
- **WHEN** a number stands level with no line of the notes beside it
- **THEN** every number of that column is a footnote of its own beside the notes, and no note gets one
