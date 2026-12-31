## ADDED Requirements

### Requirement: A letter that cannot be known is no letter
A glyph whose character is a private-use character that the tables of symbol fonts held by the reader do not explain SHALL be treated as a glyph for which the file gives no character. So SHALL every glyph of a CID font with an embedded TrueType program whose table of characters names a space for more glyphs whose outline encloses an area than for glyphs whose outline does not; the glyph for "no such glyph" and control characters do not count. Such a glyph that draws nothing SHALL be stored as a space. No letter SHALL be guessed from the code or from the other letters of the font.

#### Scenario: A form in private codes
- **WHEN** a font names U+F065 for its "e" and so on for every letter
- **THEN** the passage is stored as not text with the font's name

#### Scenario: A table made for other glyphs
- **WHEN** a font names a space for the glyphs of printed letters and "n" for the glyph that draws nothing
- **THEN** no letter of that font is stored and its passages are not text

#### Scenario: A thin space with an outline of no area
- **WHEN** a font with true letters names U+202F for a glyph whose outline encloses no area
- **THEN** its letters are stored
