## ADDED Requirements

### Requirement: A sign without a shape keeps its place in the second reading
A sign that a PDF draws with a glyph of no size, and that the second reader's library leaves out of its text, SHALL stand in the second text as the text the file declares for it. Where no text is declared, the second text SHALL hold a mark for an unknown sign. A sign that is drawn away from the line of the text drawn before it SHALL leave no mark, and a declared text SHALL be read once.

#### Scenario: A declared superscript
- **WHEN** a glyph without a shape is declared as "⁷" after "artikel 145²"
- **THEN** the second text reads "artikel 145²⁷"

### Requirement: A stored letter answers for an unknown sign only at its place
Only a raised or lowered stored letter or digit SHALL answer for that mark, since a space is drawn without a shape too, and only when a stored line holds the same letters on both sides of it, at least 8 in all, with no more letters between them than there are marks. One stored place SHALL answer for one mark, and only a letter that the second text lacks. A letter that lacks without such a mark SHALL still count as a difference.

#### Scenario: A space beside a wrong letter
- **WHEN** the stored line reads "uitstoot van CO7 in de lucht" and the page prints "uitstoot van CO", a space drawn by itself and "in de lucht"
- **THEN** the "7" counts as a difference

#### Scenario: A subscript without a shape
- **WHEN** the stored line reads "uitstoot van CO₂ in de lucht" and PDFium gives "uitstoot van CO", a sign without a shape and "in de lucht"
- **THEN** the line stands and no letter counts as a difference

#### Scenario: A letter that is simply missing
- **WHEN** the stored line reads "uitstoot van CO₂ in de lucht" and PDFium gives "uitstoot van CO in de lucht" and no sign
- **THEN** one letter counts as only in the stored text

### Requirement: A repeat in the second reading is a run
The second reading SHALL leave out a letter as drawn again only when a letter kept before it is the same, as large, and overlaps it by at least 80 % or lies within a tenth of the type size, and when a letter beside it in its text object is drawn again too or it stands there alone.

#### Scenario: A narrow letter drawn twice for weight
- **WHEN** "III" is drawn twice, 0.6 points apart, in type of 10 points
- **THEN** it is read once

#### Scenario: Two texts that cross
- **WHEN** "HAH" and "NAN" are printed over each other, so that their middle letters nearly coincide
- **THEN** both middle letters are read
