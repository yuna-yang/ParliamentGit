# document-text Specification

## Purpose
TBD - created by archiving change add-document-text. Update Purpose after archive.

## Requirements

### Requirement: PDF text as positioned blocks
The system SHALL extract the text of a document PDF into blocks that record page, position, column, reading order, a language label and an anchor unique within that PDF snapshot. Text of side-by-side columns SHALL NOT be interleaved. Page headers and footers SHALL be kept apart from body text.

#### Scenario: Two languages side by side
- **WHEN** a page prints French on the left and Dutch on the right
- **THEN** the French and Dutch paragraphs are stored as separate blocks labelled with their language

#### Scenario: Three columns
- **WHEN** a page prints French, Dutch and German columns
- **THEN** three columns are stored, each with its own language

### Requirement: No guessed language
A block whose language cannot be determined from its words or from its column SHALL be labelled as not determined.

#### Scenario: A signature line
- **WHEN** a centred line holds only a person's name
- **THEN** its language is recorded as not determined

### Requirement: Refuse unusable PDFs
An import from a case file SHALL stop, keeping the snapshot and changing no record of the case, when the file is not a PDF, cannot be read, exceeds the page limit, or has no text layer. The bulk text step SHALL in the same situations keep the snapshot, store nothing for that document, report it, and go on with the next document.

#### Scenario: Scanned document
- **WHEN** a PDF has pages but no text
- **THEN** import stops with an error saying there is no text layer

### Requirement: PDF belongs to a listed document
A PDF source SHALL name the document number it belongs to, and import SHALL stop when the dossier page does not list that document or lists it under a different address.

#### Scenario: Wrong address
- **WHEN** the manifest gives a PDF address that differs from the one on the dossier page
- **THEN** import stops and no record of the case changes

### Requirement: Passage expectations
The case check SHALL verify passages declared in the manifest against the extracted text of the named document, optionally restricted to a page and a language, and SHALL report each passage that is not found.

#### Scenario: Passage in the wrong column
- **WHEN** an expected Dutch passage was extracted into the French column
- **THEN** the check fails naming the passage, page and language

### Requirement: Document text page
The system SHALL show the extracted text of a document by page with columns side by side, an anchor on every block, a link to the official PDF, and a statement that the PDF is the authority. The page body SHALL be produced from the document's XML by the project's XSLT stylesheet, with all text escaped and without inline styles. A resolved reference to another document SHALL be a link to that page; references that cannot be opened SHALL be listed. A document without imported text SHALL say so.

#### Scenario: Text not imported
- **WHEN** a reader opens a listed document whose PDF was not imported
- **THEN** the page says the text has not been imported and links to the official PDF

#### Scenario: Markup in the text
- **WHEN** the extracted text contains characters that are HTML markup
- **THEN** they are shown as text

#### Scenario: Resolved reference
- **WHEN** the text refers to page 3 of document 001 of the same dossier and that text is imported
- **THEN** the reference is a link to page 3 of document 001

### Requirement: No control characters in stored text
The extractor SHALL remove from the extracted words the control characters that XML 1.0 cannot hold, including NUL, so that the same text is stored on every database.

#### Scenario: Font maps a glyph to NUL
- **WHEN** a PDF's font maps a glyph to U+0000
- **THEN** the stored block text does not contain it

### Requirement: A case file is the whole list of a dossier's texts
An import from a case file SHALL remove the text of any document of the dossier that the case file does not name as a PDF source, so that the records do not depend on what the bulk text step stored before.

#### Scenario: Bulk dossier taken over by an editor
- **WHEN** the bulk text step stored documents 001, 004 and 005 and a case file naming only the PDF of 001 is imported
- **THEN** only document 001 has a text

### Requirement: Only the letters painted on the page
The extractor SHALL store only the letters a reader of the printed page sees. Before the words of a page are made it
SHALL leave out:

- a letter drawn in text render mode 3, which paints nothing (a letter in mode 7 is kept: by the PDF standard its shape
  becomes the clipping path, and what is painted next shows through it);
- a letter whose centre lies outside the clipping area in force, taken as the bounding box of each clipping path,
  narrowed by every later clipping path and by the box of a form XObject, restored by Q and passed into forms;
- a letter filled in white with no stroke (render mode 0 or 4) whose centre lies on no filled shape of another colour,
  no line stroked in another colour (each segment counted with half the line width on either side, never what a stroked
  outline encloses), no image and no shading painted before it;
- a letter whose centre lies more than 2 pt outside the page's CropBox, the box turned by the page's /Rotate as the
  letters are.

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

#### Scenario: White letters on a stroked bar and inside a stroked frame
- **WHEN** a page prints a white heading on a 20 pt black line drawn with `S`, and white letters inside a thin black
  frame drawn with `re S`
- **THEN** the heading is stored and the letters inside the frame are not

#### Scenario: A rotated page with a CropBox narrower than its MediaBox
- **WHEN** a page with /Rotate 90, 180 or 270 has a CropBox off the centre of its MediaBox, and one word lies inside
  the CropBox and one outside it
- **THEN** the word inside is stored and the word outside is not, as on the same page unrotated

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

### Requirement: Sideways text read in its own direction
The extractor SHALL split the painted letters of a page by how far they are turned: the direction of the baseline in
each letter's matrix, to the nearest quarter turn; a mirrored letter counts as upright. Upright letters SHALL be read
as before. Each set turned 90, 180 or 270 degrees SHALL be read in its own reading frame, where its letters stand upright, by the same
word, line, band, column, paragraph and language steps, every line as body.

#### Scenario: A landscape table printed sideways
- **WHEN** a page prints, turned 90 degrees counter-clockwise, the heading "CANTON ELECTORAL KIESKANTON" and a table of
  two columns of four rows
- **THEN** the heading is stored as "CANTON ELECTORAL KIESKANTON", not read backwards, and each column of the
  table is a block of its own, its rows in order

#### Scenario: Turned through the text matrix or the current transformation matrix, clockwise or upside down
- **WHEN** the same table is turned with `Tm` or with `cm`, by 90, 180 or 270 degrees
- **THEN** the same blocks are stored, and the extractor gives each of them with that rotation

#### Scenario: A sideways label in the margin
- **WHEN** a label turned 90 or 270 degrees stands in the margin level with upright body text
- **THEN** the upright blocks are the same as on the page without the label, and the label is a body block of its own
  after them

#### Scenario: Turned text at the side of the sheet
- **WHEN** a turned table has a row within 30 pt of the side of the page, in the margin of its turned frame
- **THEN** that row is stored as body, not as a page header or footer

#### Scenario: Italic and mirrored letters
- **WHEN** a page prints a slanted (italic) line and a mirrored word
- **THEN** both are read with the upright letters, and the extractor gives no block as turned

### Requirement: Place and order of sideways blocks
The blocks of a turned set SHALL follow the page's upright blocks, header and footer included, with band numbers
continuing after them. Each block the extractor gives SHALL carry its rotation; the rotation is not stored, since a
stored text block has no field for it. Its box SHALL be the box of its letters on the page. The
second reading of the cross-check SHALL NOT share these rules.

#### Scenario: The place of a turned block
- **WHEN** a turned line is stored
- **THEN** its box is the box of its letters on the page
