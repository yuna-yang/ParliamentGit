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

### Requirement: Columns measured against the page's own text
The extractor SHALL measure the gutters between columns against the page's own text, in em (the median height of its
words) and in word spaces, never against a fixed width. A gutter of a page SHALL be a strip at least half an em wide
that at least four lines leave free and where the text after it starts at one x, or the text before it ends at one x,
to within 0.15 em, or through which a drawn vertical rule runs. A band SHALL take a gutter of the page only where its
own lines show it, as a wide space there that stands out from the spaces beside it on its line (two and a half times
as wide, or one and a half times beside an edge that the page aligns) or that is no stretched space (not one of three
spaces alike in a row, as those of a justified line are), as edges that line up on three of its lines, as a line that
fills its columns to both aligned edges, or as a drawn rule beside those of its lines whose space does not stand
out. The lines of a band that run through a gutter SHALL be read as full-width lines, each taking the band's gutters
where it leaves a space, and the rest of the band read again; a single line of a band that takes no gutter SHALL show
one by a space of two em, one and a half times as wide as the spaces beside it. Each column SHALL be searched for
sub-columns. Inside each column of a band of one to three lines, a space of at least two em SHALL divide it, whether
or not the band takes a gutter of the page, unless the column's line is justified (its spaces all alike). A list mark
SHALL stay with its text. The language of each column SHALL be determined as before.

#### Scenario: A gutter narrower than the word spaces of its lines
- **WHEN** a page prints two justified columns 6 pt apart, whose lines have word spaces of 7.9 to 20 pt
- **THEN** each column is a block of its own, labelled with its language

#### Scenario: Justified prose with a river of wide spaces
- **WHEN** a paragraph of justified prose has wide spaces near one place on four or five of its lines, drifting from
  line to line
- **THEN** it is stored as one block of one column

#### Scenario: A heading wrapped over two lines
- **WHEN** a band of two lines has a 9 pt space in the middle of one of them and the page's gutter elsewhere
- **THEN** the band is cut at the page's gutter only

#### Scenario: A line that runs close to the gutter
- **WHEN** the longest lines of a ragged left column end 6 pt before the right column
- **THEN** they are split at the gutter, not read as full-width lines

#### Scenario: Sub-columns inside a column
- **WHEN** a form prints a question across its column and under it the answers "a." and "b." side by side
- **THEN** the question is one block and the two answers are two columns

#### Scenario: A list mark and its text
- **WHEN** a numbered or bulleted list sets each mark ("1.", "b)", "III.", "001:", "002 :", "-") apart from its text
- **THEN** each mark stays with its text in one block

#### Scenario: Footnote numbers
- **WHEN** the notes at the foot of a page set each number apart from its note
- **THEN** the numbers stand in a column of their own beside the notes, as before

#### Scenario: A drawn rule under the headings of its columns
- **WHEN** a coordination of articles prints the article's heading over each column and draws the rule between the
  columns from the line under the headings, the right column holding one word 8.5 pt from the left one
- **THEN** the two columns are two blocks, each with its heading

#### Scenario: A drawn rule and two lines
- **WHEN** a page has only two lines of text in two languages and a rule drawn down its middle
- **THEN** the two languages are two columns

#### Scenario: Justified lines alone above a dense table
- **WHEN** each line of two justified language columns is a band of its own, because a table below with rows closer
  together sets the page's line pitch
- **THEN** each line is split at the gutter into its two languages

#### Scenario: Rows of answers between questions
- **WHEN** a form prints questions across the page, each followed by one row of two answers "a." and "b."
- **THEN** each question is one block of one column and each answer is a column of its own

#### Scenario: A row of answers whose second mark stands apart from its text
- **WHEN** under each question of a form one row prints "a. ... doit" and, 28 pt further, "b." with its text 14 pt
  after it, the answer under "a." going on for two lines
- **THEN** each row is split into its two answers, the lines under "a." staying with it

#### Scenario: Signatures side by side in each language
- **WHEN** a short band in two language columns prints two signatures on one line of each, two em or more apart
- **THEN** each signature is a column of its own

#### Scenario: Justified prose under the gutter of a table
- **WHEN** a paragraph, or a heading of three lines, in one language column has stretched spaces where a table higher
  on the page has a gutter
- **THEN** it is stored as one block of its column

#### Scenario: The heading of a table
- **WHEN** the cells of a table's heading are set apart by spaces alike, and the words of a cell by ordinary spaces
- **THEN** each cell of the heading is a column of its own

#### Scenario: A justified line with spaces of two em
- **WHEN** a paragraph of two lines has a first line justified with spaces of two em or more over the end of the second
- **THEN** it is stored as one block, in a page of two language columns as on a page of one

### Requirement: Tables read row by row
The columns of one language of a band, one of which holds at least two figures making up at least half of its cells,
SHALL be stored as one block, read row by row, the cells of a row separated by a tab. A figure SHALL be a cell of at
most three words. The columns of a band SHALL be grouped by language first: a column whose language is told opens a
group; a column that cannot be told goes with the language column on its left, or on its right when the band begins
with such a column. A table SHALL never join two languages in one row. Turned tables SHALL go through the same steps.
A band whose columns hold words SHALL stay columns.

#### Scenario: A table of figures
- **WHEN** a page prints a table of labels beside three columns of amounts aligned on their right edge
- **THEN** one block is stored whose lines are the rows, each cell separated by a tab

#### Scenario: Two columns of names
- **WHEN** a page prints a list of names in two columns
- **THEN** two columns are stored

#### Scenario: Lines listing codes
- **WHEN** an amendment in two languages lists numeric codes, four or more to a line
- **THEN** two columns of prose are stored, not a table

#### Scenario: Contents in two languages side by side
- **WHEN** a page prints the contents in Dutch and in French side by side, each entry with its page number
- **THEN** two blocks are stored, one per language, each row an entry and its page number separated by a tab

#### Scenario: A table with a label in each language
- **WHEN** a table prints a Dutch label, an amount and a French label on each row
- **THEN** the Dutch labels and the amounts are one block read row by row, and the French labels a block of their own
