## ADDED Requirements

### Requirement: A note at the foot of a column is a footnote
A block that begins under a separator SHALL have the role `footnote`, down to the footer of the page and within the
separator's column. A separator is a drawn horizontal line of 40 points to 40 % of the page's width that no other line
touches, at the left edge of the text under it, where that text opens with a number set smaller than the word behind it, or
with a sign or a number in brackets in smaller type than the text above. The small number may
touch the word, stand in brackets, or stand on the line above its note.

#### Scenario: Numbers in a column of their own
- **WHEN** the numbers 8 to 10 stand in a narrow column beside their notes, under such a line
- **THEN** the numbers and the notes are footnotes

#### Scenario: The list of documents on a cover
- **WHEN** "Zie:" and a list of documents stand in small type under such a line
- **THEN** they are body

#### Scenario: An underlined passage
- **WHEN** a line of the text is underlined and "1. De wet" stands under it in the type of the text
- **THEN** it is body

#### Scenario: The date of a cover
- **WHEN** "25 juillet 2024" stands under such a line in one type, smaller than the title above it
- **THEN** it is body

#### Scenario: Figures of a chart
- **WHEN** small figures stand beside larger words under no such line
- **THEN** they are body

### Requirement: Notes that run on are footnotes
Text under a separator that opens with no mark SHALL have the role `footnote` where a separator in the same place and of the
same length stood above notes on the page before, the type under it is that of those notes, and it is smaller than the text
above it. Where several lines stand above notes, the notes belong to the nearest.

#### Scenario: A page that opens its notes in the middle of note 3
- **WHEN** a page ends in note 3, and the next page sets the rest of its sentence and note 4 under the same line in the same type
- **THEN** the rest of note 3 and note 4 are footnotes

#### Scenario: A page without notes stands between
- **WHEN** small text stands under such a line and the page before has no notes
- **THEN** it is body

### Requirement: The role of a footnote changes nothing else
The text, the place, the anchor and the language of a footnote SHALL be those it would have as body. The counts of changes,
the versions, the amendments, the search, the citations and the checks SHALL take a footnote as they take body text; the
checks SHALL keep a list of these roles of their own.

#### Scenario: A version that ends with a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is read up to and with that note

#### Scenario: A note on an amendment sheet
- **WHEN** a note stands under the text of an amendment
- **THEN** the amendment is read as before, and the note is its footnote

#### Scenario: A reader looks for the words of a note
- **WHEN** a word that stands only in a note is searched
- **THEN** the note is found, and its link opens the document at the note
