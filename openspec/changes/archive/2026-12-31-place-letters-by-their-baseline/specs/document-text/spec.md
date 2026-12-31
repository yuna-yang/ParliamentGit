## ADDED Requirements

### Requirement: A false depth of a font moves no letter
The box of a letter SHALL reach at most half a type height below its baseline. A font that declares a greater depth SHALL be read as one that declares a quarter of a type height, before it is decided whether the letter is painted, clipped or part of a line.

#### Scenario: Lines clipped to their own area
- **WHEN** a font declares a `Descent` of -2464 and each line is clipped to its own area
- **THEN** the letters inside their area are stored, and those outside it are left out
