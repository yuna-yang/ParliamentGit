## ADDED Requirements

### Requirement: The second reader finds a false table by itself
The second reading of a PDF SHALL count as glyphs without a letter all characters of a font of which more spaces have a box with a width and a height, over the whole file, than have none. It SHALL NOT use the stored text or a rule of the first reading to find such a font.

#### Scenario: A page that shows nothing of it
- **WHEN** the spaces of a font on page 1 draw something and page 2 holds letters of that font and no space
- **THEN** the letters of both pages are left out as coded
