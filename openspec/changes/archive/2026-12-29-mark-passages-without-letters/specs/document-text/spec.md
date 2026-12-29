## ADDED Requirements

### Requirement: A passage whose font gives no letters is not text
A painted glyph for which the file gives no character, neither through its font nor through a declared text, SHALL NOT be stored as a letter or as a font code. Lines that hold such glyphs and no readable letter, figure or sign SHALL be stored, area by area, as blocks of role "not-text" that record page, position and the reason "the font of this passage gives no letters (font <name>)", naming every font of the area without its subset tag. A line that also has readable words SHALL keep them with one mark U+FFFD for each gap, and each gap's area SHALL be a not-text block after the line's block. No not-text area SHALL hold the centre of a readable letter or figure. A not-text block SHALL have the language of the column position it stands in when the text there determines one, and otherwise none. An area of lines in the top or bottom margin of its page, where page headers and footers are printed, SHALL be recorded as of the margin and SHALL NOT be joined to an area outside it.

#### Scenario: A coded annex between two paragraphs
- **WHEN** lines in a font with no ToUnicode map and no character map stand between two readable paragraphs
- **THEN** the paragraphs are stored as body blocks and one not-text block that names the font lies between them

#### Scenario: A gap within a line
- **WHEN** some glyphs within a readable line have no character
- **THEN** the line is stored with "�" at the gap and the gap's area is stored as a not-text block

#### Scenario: A coded line in the French column
- **WHEN** a line of the French column of a two-column page cannot be read
- **THEN** its not-text block has the language French

#### Scenario: A coded page number
- **WHEN** a line in the bottom margin cannot be read
- **THEN** its not-text block is recorded as of the margin

#### Scenario: A declared text
- **WHEN** such glyphs stand in a sequence that declares their text
- **THEN** the declared text is stored and no not-text block

### Requirement: A glyph that still tells what it is
A glyph with no character whose embedded TrueType outline is empty SHALL be stored as a space. A glyph with no character or a private-use character whose outline is that of a Wingdings or Symbol bullet, box, tick, cross, arrow or minus sign of the published tables SHALL be stored as the plain character of its kind, whatever its font is called; a private-use code of a font named Wingdings or Symbol SHALL be read by the same tables. No glyph table SHALL be guessed for a text font.

#### Scenario: A Wingdings bullet without a character map
- **WHEN** the embedded Wingdings subset has no character map and the glyph's outline is that of a code of the tables
- **THEN** the table's character is stored

#### Scenario: An unknown outline
- **WHEN** the outline is none of those known
- **THEN** the glyph is not text

## MODIFIED Requirements

### Requirement: Refuse unusable PDFs
An import from a case file SHALL stop, keeping the snapshot and changing no record of the case, when the file is not a PDF, cannot be read, exceeds the page limit, or has no text layer. The bulk text step SHALL in the same situations keep the snapshot, store nothing for that document, report it, and go on with the next document. A file has no text layer when the characters of its text and its glyphs without letters outside the page margins come together to fewer than 20; so a file whose text is wholly in fonts that give no letters has one, and its not-text blocks SHALL be stored, while a stray glyph or a coded page header on a scanned page does not make one.

#### Scenario: Scanned document
- **WHEN** a PDF has pages but no text
- **THEN** import stops with an error saying there is no text layer

#### Scenario: A document wholly in fonts without letters
- **WHEN** every line of a PDF is in a font that gives no letters
- **THEN** the document is stored with not-text blocks only

#### Scenario: A scanned page with one stray glyph
- **WHEN** the only text of a PDF is one glyph without a letter, or lines without letters in its page margins
- **THEN** import stops with an error saying there is no text layer
