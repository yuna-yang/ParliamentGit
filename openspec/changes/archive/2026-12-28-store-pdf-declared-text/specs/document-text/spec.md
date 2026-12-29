## ADDED Requirements

### Requirement: The declared text of glyphs is stored
For a marked-content sequence with `/ActualText` in its property list (given inline or by name, on a page or in a
form XObject, under any tag), the system SHALL store the declared text in the place of the text of the glyphs inside
the sequence, composed (NFC). When the text holds as many characters as the sequence holds glyphs, each glyph SHALL
keep its box; otherwise the box of the painted glyphs SHALL be divided evenly among the characters along the baseline.
Of nested sequences the outer one SHALL count. A declared text of a sequence whose glyphs are not painted, or that
holds no glyph, SHALL store nothing. The extractor version SHALL be `pdftext-0.7`.

#### Scenario: A declared trema
- **WHEN** a glyph that gives "e" stands in a sequence that declares "ë"
- **THEN** the stored word holds "ë" at that place and the lines and paragraphs are as before

#### Scenario: A named property list in a form
- **WHEN** the sequence names a property list of the form's resources
- **THEN** its declared text is stored

#### Scenario: A space declared where nothing is printed
- **WHEN** a space glyph between two parts of a word is declared as a soft hyphen or a zero-width space
- **THEN** no space and no invisible character is stored there

#### Scenario: A printed hyphen declared as a soft or non-breaking hyphen
- **WHEN** a glyph that gives "-" is declared as U+00AD or U+2011
- **THEN** "-" is stored

#### Scenario: A control character declared over a space
- **WHEN** a space glyph is declared as a control character (a tab mark of the layout program)
- **THEN** the space stays

### Requirement: A declared text that cannot stand in for its glyphs is refused
The system SHALL keep the glyphs' own text, and SHALL log one warning for the file naming the page and the reason,
when a declared text is not a string, is empty, does not decode, holds U+FFFD, a surrogate, a private or unassigned
character or a direction override, shows nothing where its glyphs show something, keeps under half of their letters
and digits, has as many characters as glyphs and fewer of them that show something, is longer than 32 characters plus
4 per glyph, has another number of characters than glyphs that lie on
more than one line or are only partly painted, stands in a sequence that never ends, or is named by a property list
that the resources do not hold. A refusal SHALL NOT stop the reading of the file.

#### Scenario: A replacement character
- **WHEN** a sequence declares U+FFFD over dot leaders
- **THEN** the dots are stored and a warning names the page and the reason

#### Scenario: A printed letter declared as nothing
- **WHEN** a sequence of two letters declares a letter and a control character, a zero-width space or a space
- **THEN** both letters are stored and a warning is logged

#### Scenario: Nothing declared over a word
- **WHEN** a sequence over letters declares an empty string, or only spaces
- **THEN** the letters are stored and a warning is logged
