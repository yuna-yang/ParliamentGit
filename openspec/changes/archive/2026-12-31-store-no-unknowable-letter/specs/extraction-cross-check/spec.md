## ADDED Requirements

### Requirement: The second reader finds a false table by itself
The second reading of a PDF SHALL count as glyphs without a letter all characters of an embedded font of which more kinds of space have a box with a width and a height, over the whole file, than have none. Fonts of one name with different programs SHALL be told apart. It SHALL NOT use the stored text or a rule of the first reading to find such a font.

#### Scenario: A page that shows nothing of it
- **WHEN** the spaces of a font on page 1 draw something and page 2 holds letters of that font and no space
- **THEN** the letters of both pages are left out as coded
