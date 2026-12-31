## MODIFIED Requirements
### Requirement: Only the letters painted on the page
The extractor SHALL store only the letters a reader of the printed page sees. Before the words of a page are made it
SHALL leave out:

- a letter drawn in text render mode 3, which paints nothing (a letter in mode 7 is kept: by the PDF standard its shape
  becomes the clipping path, and what is painted next shows through it);
- a letter whose centre lies outside the clipping area in force, taken as the bounding box of each clipping path,
  narrowed by every later clipping path and by the box of a form XObject, restored by Q and passed into forms;
- a letter painted without any opacity, or in the colour of its ground: what was painted last under its centre and near each of its corners, a fill,
  a stroked line (half the line width on either side, never what an outline encloses), or else the white page;
- a letter under an opaque fill painted after it, at its centre and near each of its corners;
- a letter whose centre lies more than 2 pt outside the page's CropBox, the box turned by the page's /Rotate as the
  letters are.

The advance of a letter left out SHALL be kept, so that the letters after it stay in place. What cannot be judged (a pattern, a blend mode, a soft mask, what an image shows) SHALL NOT make a letter disappear.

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

#### Scenario: White letters on a stroked bar and inside a stroked frame
- **WHEN** a page prints a white heading on a 20 pt black line drawn with `S`, and white letters inside a thin black
  frame drawn with `re S`
- **THEN** the heading is stored and the letters inside the frame are not

#### Scenario: A rotated page with a CropBox narrower than its MediaBox
- **WHEN** a page with /Rotate 90, 180 or 270 has a CropBox off the centre of its MediaBox, and one word lies inside
  the CropBox and one outside it
- **THEN** the word inside is stored and the word outside is not, as on the same page unrotated

#### Scenario: A footer under a white box
- **WHEN** a page draws the footer of another session, then a white box over it, then the right footer
- **THEN** only the last footer is stored, and the letters under the box are counted as covered

#### Scenario: A box that lets through
- **WHEN** a box drawn after a line has half opacity or multiplies its colour with what lies under it
- **THEN** the line is stored

#### Scenario: A colour without ink
- **WHEN** letters are drawn in a separation with tint 0
- **THEN** they are white, and are not stored on the white page
