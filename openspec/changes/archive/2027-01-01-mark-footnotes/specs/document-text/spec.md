## ADDED Requirements

### Requirement: A note at the foot of a column is a footnote
A block that begins under a separator SHALL have the role `footnote`, down to the footer of the page and within the
separator's column. A separator is a drawn horizontal line of 40 points to 40 % of the page's width that no other line
touches, at the left edge of the text under it, where that text opens with a number set smaller than the word behind it, or
with a sign or a number in brackets in smaller type than the text above.

#### Scenario: Numbers in a column of their own
- **WHEN** the numbers 8 to 10 stand in a narrow column beside their notes, under such a line
- **THEN** the numbers and the notes are footnotes

#### Scenario: The list of documents on a cover
- **WHEN** "Zie:" and a list of documents stand in small type under such a line
- **THEN** they are body

#### Scenario: An underlined passage
- **WHEN** a line of the text is underlined and "1. De wet" stands under it in the type of the text
- **THEN** it is body

#### Scenario: Figures of a chart
- **WHEN** small figures stand beside larger words under no such line
- **THEN** they are body

### Requirement: The role of a footnote changes nothing else
The text, the place, the anchor and the language of a footnote SHALL be those it would have as body. The counts of changes,
the versions, the search, the citations and the check of the stored text SHALL take a footnote as they take body text.

#### Scenario: A version that ends with a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is read up to and with that note
