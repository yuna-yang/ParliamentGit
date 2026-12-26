# Spec Delta

## ADDED Requirements

### Requirement: Only the letters painted on the page
The extractor SHALL store only the letters a reader of the printed page sees. Before the words of a page are made it
SHALL leave out:

- a letter drawn in text render mode 3, which paints nothing (a letter in mode 7 is kept: it adds its shape to the
  clipping path, and a gradient or picture painted next shows through it);
- a letter whose centre lies outside the clipping area in force, taken as the bounding box of each clipping path,
  narrowed by every later clipping path and by the box of a form XObject, restored by Q and passed into forms;
- a letter filled in white with no stroke (render mode 0 or 4) whose centre lies on no filled shape of another colour,
  no image and no shading painted before it;
- a letter whose centre lies more than 2 pt outside the page's CropBox.

The advance of a letter left out SHALL be kept, so that the letters after it stay in place.

#### Scenario: The previous page of a table outside the page
- **WHEN** a page holds text at x = -300, outside its box
- **THEN** that text is not stored and the page's own text is

#### Scenario: A pasted annex clipped to its box
- **WHEN** a page clips to a box and draws "Nr. 8 van de heer Van Quickenborne" below it
- **THEN** that line is not stored, and text drawn after the clip is restored is stored

#### Scenario: Invisible text before visible text
- **WHEN** a text object draws a word in render mode 3 and then a word in mode 0
- **THEN** only the second word is stored, at the place it is printed

#### Scenario: White letters
- **WHEN** a page prints white letters on the white page and white letters on a black box
- **THEN** the letters on the white page are not stored and the letters on the black box are

### Requirement: Each painted letter once
A letter with the same text, font, size and direction as a letter already kept, within 1 pt and within half its width
of it in both directions,
SHALL be left out, after the letters that are not painted were left out. Each letter SHALL be measured against the
letters kept, not through a chain of other letters. These rules SHALL use pdfplumber's own data only; the second reading of
the cross-check SHALL NOT share them.

#### Scenario: A heading drawn twice for a bold effect
- **WHEN** a page draws "Amendementen" twice, 0.3 pt apart, and its page number "5" twice
- **THEN** the stored text holds "Amendementen" and "5", once each

#### Scenario: The same word twice on a line
- **WHEN** a line prints "dat dat"
- **THEN** both words are stored

#### Scenario: Letters of a rotated table
- **WHEN** a rotated line prints "ee" and letters "e" of other lines lie between their heights
- **THEN** both letters of "ee" are stored

#### Scenario: Two narrow letters in small type
- **WHEN** a line in 4 pt type prints "Wellicht alleen", whose letters "l" are less than 1 pt apart
- **THEN** every letter is stored
