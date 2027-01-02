## MODIFIED Requirements

### Requirement: The headings of an amendment sheet are counted by rules of their own
The check of the amendment numbers SHALL count, in the text of the second reading, the lines that begin with a capital N, a number and somebody who tables an amendment (a title, the government or a name, with or without "van" or "de"), by rules written apart from the amendment reader's, and SHALL leave out signs without a width and the sign that the second reading writes for a glyph that draws nothing (U+FFFC). Each heading SHALL count for the language of its words, whatever form its "N" has.

#### Scenario: A sign without a width before the preposition
- **WHEN** a line reads "N° 86", a hair space, a sign without a width, "de M. Tester"
- **THEN** it is the French heading of amendment 86

#### Scenario: A glyph that draws nothing inside a heading
- **WHEN** the second reading gives "Nr. 12", U+FFFC, " van de regering"
- **THEN** it is the Dutch heading of amendment 12, shown without that sign
