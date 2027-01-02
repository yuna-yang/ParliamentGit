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
A block whose language cannot be determined from its words, from its column, or from the pages beside it SHALL be labelled as
not determined.

#### Scenario: A signature line
- **WHEN** a centred line holds only a person's name
- **THEN** its language is recorded as not determined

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
- a letter painted without any opacity, or in the colour of its ground: what was painted last under its centre and near each of its corners, a fill,
  a straight stroked line (half the line width on either side and not beyond its ends, never what an outline encloses), or else the white page;
- a letter under an opaque fill or straight stroked line painted after it, at its centre and near each of its corners;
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

#### Scenario: A footer under a white box
- **WHEN** a page draws the footer of another session, then a white box over it, then the right footer
- **THEN** only the last footer is stored, and the letters under the box are counted as covered

#### Scenario: A box that lets through
- **WHEN** a box drawn after a line has half opacity or multiplies its colour with what lies under it
- **THEN** the line is stored

#### Scenario: A colour without ink
- **WHEN** letters are drawn in a separation with tint 0
- **THEN** they are white, and are not stored on the white page

### Requirement: What cannot be judged hides no letter
Whatever is painted over or under a letter SHALL hide it only where its place, its colour and its opacity are certain. A
letter SHALL NOT disappear because of an image, a shading, a pattern or an index; a blend mode, a soft mask or
overprinting; a slanted or dashed stroke; a clip that is not one upright box; a layer, which may be switched off; a very
complicated outline; or a large letter under a small one.

#### Scenario: A cover cut by a clip of two boxes
- **WHEN** a fill drawn after a word is clipped to two boxes on either side of that word
- **THEN** the word is stored

#### Scenario: A form drawn in white
- **WHEN** a page sets white, and then draws a form that writes on a black box without setting a colour
- **THEN** its letters are white and stored, since a form begins in the colours of what draws it

#### Scenario: Overprinting
- **WHEN** a box without ink overprints a line
- **THEN** the line is stored: on paper the box leaves nothing there; under a black box it is not

#### Scenario: A separation whose tint 0 shows ink
- **WHEN** letters are drawn with tint 0 in a separation whose function gives red for it
- **THEN** they are stored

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
- **WHEN** each line of two justified language columns is a band of its own: the lines stand two type heights or more
  apart and a table below has rows closer together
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
or two of which hold nothing but figures, SHALL be stored as one block, read row by row, the cells of a row separated by a tab. A figure SHALL be a cell of at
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

#### Scenario: One row of a table between blank lines
- **WHEN** the rows of a table stand a blank line apart, each with a label and two amounts
- **THEN** each row is stored as one block, its cells separated by a tab

### Requirement: Lines from the height of the letters
The extractor SHALL put a word in the line whose extent from top to bottom covers most of the word's box and more than
half of it, the tallest words founding the lines. A smaller word that touches its neighbour (nearer than 0.15 of the
taller height, with no printed space) SHALL be stored as part of that word.

#### Scenario: A subscript
- **WHEN** a page prints "CO2-uitstoot" with the 2 set small and lowered
- **THEN** the line holds "CO2-uitstoot" and no line holds the 2 alone

#### Scenario: A raised footnote call
- **WHEN** a footnote number is set small and raised after a word
- **THEN** it is stored in the line of that word

#### Scenario: Small figures in a table
- **WHEN** a row prints a label in 10 pt and its amounts smaller, lower on the line
- **THEN** label and amounts are one row

### Requirement: Words that are not one line
A word SHALL NOT join a line more than two and a half times as tall as itself. A word SHALL NOT join a line that
already holds a word at its place from left to right, where it is smaller than the line or stands on another baseline
than that word (more than 0.15 of its height away).

#### Scenario: A tall sign beside small lines
- **WHEN** a sign three times as tall stands beside two or three lines of small type
- **THEN** the lines stay separate lines

#### Scenario: Two rows printed over each other
- **WHEN** two rows of words stand 4 pt apart and their words cross from left to right
- **THEN** they are two lines, the words of each in their order

### Requirement: Paragraphs and bands end at a blank line
The extractor SHALL end a paragraph, and a band, where the distance from one line to the next is more than 1.45 times
the pitch of lines of the upper line's type height. Distances SHALL be measured from the foot of the line's largest
type, except where one of the two lines is more than 2.5 times as tall as the other (a tall sign): then from top to
top. A raised or lowered sign SHALL NOT enlarge a line's type height.

#### Scenario: A signature page
- **WHEN** a page prints an article, then after one blank line "Gegeven te Brussel, 2 mei 2026", then after one blank
  line the signatures
- **THEN** the dating line is a block that begins with "Gegeven te Brussel" and holds no line of the article or the
  signatures

#### Scenario: A page of short lines each a blank line apart
- **WHEN** every line of a page stands a blank line from the next and the lines do not reach the right edge of the page
- **THEN** each line is a paragraph of its own

#### Scenario: A double-spaced page
- **WHEN** a page prints running text with a distance of 2.4 type heights between its lines, the lines full
- **THEN** each paragraph is one block, not one block per line

#### Scenario: A raised footnote call behind a word
- **WHEN** a footnote call is raised behind the last word of one line of a paragraph
- **THEN** the paragraph stays one block

#### Scenario: Notes in small type
- **WHEN** a page prints body text in 10 pt and below it notes in 8 pt set closer
- **THEN** the lines of a paragraph of the body stay one block

### Requirement: A blank line needs white
No paragraph and no band SHALL end where less than half a type height of white lies between two lines. White is not
asked of a sign two and a half times as tall as the line beside it.

#### Scenario: Headings set closer than their type
- **WHEN** lines of 6 pt type are set 5.5 pt apart and the next line leaves 2.5 pt of white
- **THEN** they are one block

### Requirement: A full line closely followed runs on
A line of justified text whose next line is of its type size (within a tenth) and stands less than two type heights
below SHALL run on into it, whatever the pitch, since no empty line fits between them. A line is one of justified text when three lines or more of its column or
page end where it ends (within 0.5 pt) and it spans at least half the width those lines span.

#### Scenario: Small type set wide above closely set footnotes
- **WHEN** a quoted text in 6.8 pt is set 12.3 pt from line to line above footnotes in 6.8 pt set 8.2 pt apart
- **THEN** the lines of the quoted text stay one block

#### Scenario: Footnotes close under a full last line
- **WHEN** 8 pt footnotes start 18.6 pt below the full last line of two columns of 10 pt text
- **THEN** the footnotes start a band of their own and the body of each column stays one block

### Requirement: The pitch of a type height
The pitch SHALL be the median of the first group of alike distances, from the smallest up, that makes a fifth of the
distances between lines of that type height running under each other, and two at least, where a group is one distance
and those up to 1.25 times as large: measured in the column, else on the page, else the type height itself. A distance
SHALL be measured from the foot of one line to the foot of the next, and from top to top where one of the two lines is
more than 2.5 times as tall as the other (a tall sign). A distance of two type heights or more SHALL count towards a
pitch only where most of the lines above such distances are full, and a distance of three type heights or more never.
Where such double distances outnumber the single ones of a type height, the pitch SHALL be taken from them alone.

#### Scenario: Mostly blank lines
- **WHEN** most distances on a page are blank lines and two lines of a wrapped title stand one pitch apart
- **THEN** the blank lines end paragraphs

#### Scenario: A single-spaced quote on a double-spaced page
- **WHEN** two justified paragraphs of four lines set 24 pt apart are followed by a quote of four lines set 12 pt apart
- **THEN** each paragraph and the quote are one block, not one block per line

### Requirement: The declared text of glyphs is stored
For a marked-content sequence with `/ActualText` in its property list (given inline or by name, on a page or in a
form XObject, under any tag), the system SHALL store the declared text in the place of the text of the glyphs inside
the sequence, composed (NFC). When the text holds as many characters as the sequence holds glyphs, each glyph SHALL
keep its box; otherwise the box of the painted glyphs SHALL be divided evenly among the characters along the baseline.
Of nested sequences the outer one SHALL count. A declared text of a sequence whose glyphs are not painted, or that
holds no glyph, SHALL store nothing. The extractor version SHALL change with every change of the reading rules.

The declared text SHALL be stored as written with these exceptions: a control character is not stored (a space glyph
declared as one stays a space); a space glyph declared as a character that prints nothing (a soft hyphen, a zero-width
space or joiner, a Hangul filler) is left out, and the character is not stored; a printed "-" declared as U+00AD or
U+2011 stays "-". Where only one of two drawings of a glyph at one place (a bold effect) stands in a sequence that
changes its text, the glyph SHALL be stored once, with the declared text.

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

#### Scenario: A glyph that the font maps to no character
- **WHEN** such a glyph, which pdfminer names "(cid:N)", stands in a sequence that declares letters
- **THEN** the declared letters are stored and nothing is logged

#### Scenario: A word drawn twice with one drawing declared
- **WHEN** a word is drawn twice at one place and one drawing stands in a sequence that declares another text
- **THEN** the declared text is stored once

#### Scenario: An operator without its operand inside a sequence
- **WHEN** a `BDC` or `BMC` with a missing operand, and its `EMC`, stand inside a sequence that declares a text
- **THEN** the declared text takes the place of all the glyphs of that sequence

### Requirement: A declared text that cannot stand in for its glyphs is refused
The system SHALL keep the glyphs' own text, and SHALL log one warning for the file naming the page and the reason,
when a declared text is not a string, is empty, does not decode (a UTF-16LE byte order mark, or a byte that
PDFDocEncoding gives no character, NUL included), holds U+FFFD, a surrogate, a private or unassigned character or a
direction override, shows nothing where its glyphs show something (a Hangul filler shows nothing, a glyph without a
character shows something), keeps under half of their letters and digits (a glyph without a character has none), has as
many characters as glyphs and fewer of them that show something, has another number of characters than glyphs, fewer of
them that show something, and lacks a printed punctuation mark or symbol of the glyphs (compared in NFKC, spacing
accents aside), is longer than 32 characters plus 4 per glyph, has another number of characters than glyphs that lie on
more than one line or are only partly painted, stands in a sequence that never ends, or is given to an operator without
its tag. The same warning SHALL report a property list name that the resources do not hold, except for optional content
(`/OC`), and SHALL say that a declared text was refused or a property list was not found. A refusal SHALL NOT stop the
reading of the file.

#### Scenario: A replacement character
- **WHEN** a sequence declares U+FFFD over dot leaders
- **THEN** the dots are stored and a warning names the page and the reason

#### Scenario: A printed letter declared as nothing
- **WHEN** a sequence of two letters declares a letter and a control character, a zero-width space or a space
- **THEN** both letters are stored and a warning is logged

#### Scenario: Nothing declared over a word
- **WHEN** a sequence over letters declares an empty string, or only spaces
- **THEN** the letters are stored and a warning is logged

#### Scenario: A sign dropped with fewer characters
- **WHEN** a sequence over "-5%" declares "5"
- **THEN** "-5%" is stored and a warning is logged

#### Scenario: Optional content without its property list
- **WHEN** a `/OC` sequence names a property list that the resources do not hold
- **THEN** its glyphs are stored and nothing is logged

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

### Requirement: A file that holds its document twice is stored once
The system SHALL take a PDF as holding its document twice when it has an even number of pages, the words of its second half match those of its first half page against page at 0.95 or more of the words of the longer half, every page of the second half shares at least half of its words with the page at its place in the first, each half holds at least 100 words, and the two halves are the same text: the same letters and figures and the same numbers over each half, however lines and pages broke, and, on a page that holds the letters and figures of its counterpart, in the same order; and no page both has numbers its counterpart lacks and lacks numbers it has. It SHALL then store only the pages of the first copy, store their number as the pages of the text, record the page the second copy starts on, and show on the document's page the note "the file holds the document twice from page N; the second copy is not stored". Bookmarks of the file SHALL NOT decide this. The run log of a bulk import step SHALL give the note for each document it so stores.

#### Scenario: A doubled file
- **WHEN** a file of 6 pages prints its pages 1 to 3 again as pages 4 to 6, with a line broken otherwise in one of them
- **THEN** the stored text holds pages 1 to 3 only, its record names page 4, and the document page shows the note

#### Scenario: Two amendments with one justification
- **WHEN** the two halves of a sheet differ only in the number of the amendment and of the article
- **THEN** every page is stored and both amendments are read

#### Scenario: Numbers exchanged between two pages
- **WHEN** the number on one page of the first half stands on another page of the second half and that page's number on the first
- **THEN** every page is stored

#### Scenario: A page break that falls elsewhere
- **WHEN** a line at the foot of a page of the first copy stands at the head of the next page in the second
- **THEN** the file is still taken as holding its document twice

#### Scenario: A repeated bookmark over other text
- **WHEN** a file has a later top-level bookmark that names the document again and the text from there is other text
- **THEN** every page is stored and no note is made

#### Scenario: A second half that differs on a page
- **WHEN** the second half matches the first but one of its pages shares less than half of its words with its counterpart
- **THEN** every page is stored

#### Scenario: Repeated text inside a document
- **WHEN** an annex prints the articles of the bill again, or two language columns stand side by side
- **THEN** every page is stored

### Requirement: A false depth of a font moves no letter
A font that declares that its letters reach more than half a type height below the baseline SHALL be read as one that declares a quarter of a type height, before it is decided whether the letter is painted, clipped or part of a line.

#### Scenario: Lines clipped to their own area
- **WHEN** a font declares a `Descent` of -2464 and each line is clipped to its own area
- **THEN** the letters inside their area are stored, and those outside it are left out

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

### Requirement: Type too small to read is no text
A letter SHALL be left out when its type, the font size as scaled on the page, is smaller than 1 point and its box is smaller than 2 points in both directions. A small sign in type of ordinary size SHALL be stored. In a Type 3 font, which has a scale of its own, the height its glyphs can have SHALL count instead of the type size.

#### Scenario: A digit in half-point type
- **WHEN** a page prints a digit in type of half a point beside a line in type of 10 points
- **THEN** the line is stored and the digit is not

#### Scenario: A full stop
- **WHEN** a sentence in type of 10 points ends in a full stop whose ink is smaller than 1 point
- **THEN** the full stop is stored

### Requirement: A drawn rule parts the words on its two sides
The extractor SHALL part two words of a line between which a drawn upright rule stands that a reader sees in print: a line,
the side of a box, or any thin straight part of a path that draws a whole grid, also where a cell's ground covers half of its
thickness. A rule under an opaque shape or in the colour of its ground SHALL part nothing, nor SHALL a sign as short as a letter
drawn as a line.

#### Scenario: A table row alone among prose
- **WHEN** one row of two cells with a rule between them stands above a paragraph
- **THEN** each cell is a line of its own and the paragraph stays whole

#### Scenario: A rule that is not seen
- **WHEN** a page draws a middle line and paints a white sheet over it
- **THEN** no line of text is cut there

### Requirement: Rows between drawn rules are a band of their own
Where drawn rules part words in some lines of a band that no gutter of that band parts, the extractor SHALL read those lines as
a band of their own, with the rules and the gutters of the band that still part its words.

#### Scenario: A table between two columns of text
- **WHEN** the row of a ruled table with eight cells stands between paragraphs in two columns
- **THEN** each cell is stored apart and the two columns of text stay as they are

### Requirement: A gutter that many lines show holds in few lines
A gutter that at least eight lines of a page show SHALL hold in a short paragraph whose words leave it free, unless its word
spaces are as wide. A few long labels that reach into such a gutter, a quarter of its lines at most, SHALL NOT hide it from the other lines; on fewer
than eight lines they do, since the spaces of stretched prose meet by chance.

#### Scenario: A label as long as its column is wide
- **WHEN** a form prints labels and answers in two columns and one label ends 5 pt before its answer
- **THEN** that label and its answer are two cells like the others

#### Scenario: The last word of a stretched line
- **WHEN** a justified line of prose has a word where a column of the table below begins
- **THEN** the line stays whole

### Requirement: One cell beside a justified column
A word or short text beside a column of at least four lines that end at one place SHALL be a column of its own, where the space
before it stands out from the word spaces of its line.

#### Scenario: A note beside an article
- **WHEN** "Opgeheven" stands beside the first of five justified lines
- **THEN** it is not joined to that line

### Requirement: A list mark goes with the text it marks
A list mark alone in its column, or set apart behind the text before it, SHALL be stored with the text in the next column, and so
SHALL a bullet or an arrow alone in its cell. A dash, a percent sign, the sign of a currency and an abbreviation in brackets
are no such marks. A mark SHALL NOT pass a drawn rule, nor SHALL a letter or number leave a column that holds texts too.

#### Scenario: A table of signs
- **WHEN** a table without rules holds "Geen", "a)" and "II." in its middle column
- **THEN** each stays in its cell

#### Scenario: Two answers side by side
- **WHEN** a form prints "a." with its answer and, beside it, "b." set apart before a second answer
- **THEN** the second answer is stored as "b." followed by its text

### Requirement: The last lines of a text go on in its columns
Lines that are too few to show a gutter SHALL take one that the page before showed between two columns aligned on both its
edges, with text and not list marks or numbers on its left, when no line runs through it, each line with words on both sides touches one of its edges or stands
out there, and at least one fills both columns. Two lines that by themselves fill two columns, one of them with a space at
least twice as wide as those beside it, SHALL be two columns.

#### Scenario: Two lines left of a text in two languages
- **WHEN** a page begins with the last two lines of a text that the page before prints in two columns
- **THEN** each column is a block of its own

#### Scenario: Prose after a page of columns
- **WHEN** a page in two columns is followed by a page of full-width justified lines
- **THEN** those lines stay whole

### Requirement: The gutter between the two languages of a page
A page has a gutter between its two languages where the lines that show this gutter and no other have text in one language
before it and in another after it. A label, its figures and the translated label of a table SHALL NOT show such a gutter.

#### Scenario: A table with labels in two languages
- **WHEN** each row has a Dutch label, a figure and the French label
- **THEN** the figure stays in the row of its label

### Requirement: Whole lines on each side of that gutter are two columns
Where whole lines stand on both sides of the gutter between the two languages, beside each other or beside the rule drawn in
it, and none runs through it, the extractor SHALL store the sides as two columns, also when no single line has words on both
sides. Signs without letters or figures are no lines here.

#### Scenario: Headings a few points apart
- **WHEN** "VERANTWOORDING" stands in the left half and "JUSTIFICATION" 8 pt lower in the right half of a sheet
- **THEN** each is stored in a block of its own

#### Scenario: One line under the other
- **WHEN** no rule is drawn beside a short line on the left and the next one, wholly below it, on the right
- **THEN** they are no two columns

### Requirement: The same table in two languages is two tables
Where the drawn rule between the two languages of a page runs from above a table to below it, and most of its rows with figures
have the same figures on both sides, with text before them on both sides or on neither, the extractor SHALL store a table for
each side. A table that runs across the page
SHALL stay one, also where that rule goes through it.

#### Scenario: Years and amounts in both halves
- **WHEN** both halves print the same six years with the same amounts
- **THEN** two tables of two columns are stored

#### Scenario: A table across the page
- **WHEN** a table has a Dutch label, seven years and a French label on each row
- **THEN** each row is stored whole

#### Scenario: The same amount for every year
- **WHEN** such a table has six years with one amount, and the rule between the languages runs through it
- **THEN** each row is stored whole

### Requirement: Equal stretched lines are one piece of evidence
Lines with the same words whose spaces are stretched to fill the column SHALL count once when the page is searched for
columns. Equal lines whose spaces are not stretched, the rows of a form, SHALL count each.

#### Scenario: A sentence under each rate
- **WHEN** the same justified line is printed under five headings
- **THEN** it is stored whole each time

#### Scenario: A form
- **WHEN** a form prints "Advies", "Ja" and "Neen" on five rows
- **THEN** it has three columns

### Requirement: Rows of letters from their own type
The extractor SHALL put a letter in a row where its top or its foot lies within 0.3 of the height of the type of the row's
own, and never farther than 3 points. Rows SHALL NOT be linked by letters that stand between them. No letter that is printed
SHALL be lost for want of a row.

#### Scenario: Small type in close rows
- **WHEN** a table prints rows 4.6 pt apart in 4 pt type, with figures at a height between them
- **THEN** the words of each row are stored whole

#### Scenario: Raised and lowered signs
- **WHEN** a page prints "artikel12" with the number raised, "1er" or "CO2" in type of 5, 7 or 10 pt
- **THEN** the sign stays part of its word

### Requirement: Letters side by side choose one row
Where letters that stand together at one height fit more than one row, all of them SHALL go to the row with the letter nearest
to them.

#### Scenario: A sign of a taller font
- **WHEN** "l'avant-projet" is set in small capitals with an apostrophe and a hyphen of the text's font
- **THEN** it is stored as "l'avant-projet"

### Requirement: The end of a word from the white around it
A word SHALL end where the white before the next letter exceeds the usual white between the letters around it, in the same
column, by more than 0.04 of the type height where a space is printed there, and 0.15 where none is; where none is, the white
itself SHALL exceed 0.15 too. Where the white around is not even, the tighter side tells it, or else it counts as none.
Figures set apart do not make a line letter-spaced.

#### Scenario: Letter-spaced type
- **WHEN** "begroting van de" is set with 2.2 points after each letter, beside a column set normally
- **THEN** it is stored as three words

#### Scenario: A space printed on a letter
- **WHEN** a font without widths prints its spaces on top of the letters of a word
- **THEN** the word is stored whole

#### Scenario: Figures in narrow columns
- **WHEN** a row holds eight figures of one digit, 9 points apart
- **THEN** they are eight words

### Requirement: One baseline in a phrase
A word SHALL NOT join a line that holds words of its own type size whose feet differ from its own by more than 0.3 of the
type height, where the phrases they belong to run into each other: where less white than 0.6 of the type height is between
them. Words of one baseline with less white between them than one type height are one phrase.

#### Scenario: A text box that begins half a line lower
- **WHEN** a box of text stands close beside another one, 4 points lower in 10 pt type
- **THEN** the lines of the two boxes do not mix

#### Scenario: A table cell a little lower
- **WHEN** an amount stands 4 points lower than its label, in a column of its own
- **THEN** label and amount are one row

### Requirement: The language of a column from the pages beside it
A column of a two-column page whose text does not tell its language SHALL take the one that the nearest pages before and
after, at most three away, with two columns told by their own text, give it, if they agree and the other column is told and
agrees. Where only one page speaks, the column SHALL hold words of that language.

#### Scenario: A French column that quotes Dutch
- **WHEN** half of a French column quotes Dutch articles, and the pages beside it have Dutch on the left and French on the right
- **THEN** every block of the column is French, its article headings too

#### Scenario: One language in both columns
- **WHEN** a coordinated text has Dutch in both columns, page after page
- **THEN** both columns stay Dutch

### Requirement: A page neither of whose columns tells its language
Where neither column is told, the nearest told pages on both sides SHALL speak and agree, and more of the page's words SHALL
fit them than speak against them, 80 % of them with quotations left out, or none tell and both columns of those pages hold
one language.

#### Scenario: Article numbers alone in a coordinated text
- **WHEN** a page of such a text holds only an article number in each column
- **THEN** both take the language of the pages beside it

#### Scenario: A page whose columns stand the other way round
- **WHEN** the abbreviations on page 2 have French on the left, and the pages after it Dutch
- **THEN** the page's blocks keep their own reading

### Requirement: Pages with one language in both columns
Pages with one language in both columns SHALL say nothing of a column beside them that holds words of another.

#### Scenario: A quotation that fills both columns of the pages beside it
- **WHEN** the pages before and after hold one French quotation in both columns, and the page between has a Dutch column
- **THEN** that column stays Dutch

### Requirement: Text in the other language follows its column only as a quotation
Text that tells another language than its column is given SHALL take the column's only where half or more of it also stands
in the other column, on that page or the next to it, or where its running words, in lower case, of two
letters or more and outside quotation marks, are not more of that language than of the column's. Other such text SHALL keep its own reading, and text that tells no
language beside it in its band of the page SHALL stay as it is.

#### Scenario: A table in one language across both columns
- **WHEN** a Dutch table stands across both halves of a page with two languages
- **THEN** its right half stays Dutch, and its figures without words stay undetermined

#### Scenario: A name or words in quotation marks
- **WHEN** a French column holds "N° 6 de M. Van Quickenborne", or a Dutch one an instruction that quotes a French sentence
- **THEN** the heading is French and the instruction Dutch

### Requirement: Ordinals are no words
Letters that follow a figure without a space, as in "1er", SHALL NOT count as a word of any language.

#### Scenario: A French table of article numbers
- **WHEN** a column holds "1649bis, § 1er" and other such references only
- **THEN** it is not told Dutch by "er"

### Requirement: A column filled by a quotation
A column told in one language SHALL take the other where it holds at least 40 letters of confidently read text in that
language, the other column agrees, and the nearest told pages on both sides give it that language.

#### Scenario: A long quotation in both columns
- **WHEN** both columns quote a Dutch judgment at length and the right one goes on in French, between pages with French on the right
- **THEN** the right column is French

#### Scenario: Nothing but the quotation
- **WHEN** both columns of a page hold only the Dutch quotation
- **THEN** both stay Dutch

### Requirement: A note at the foot of a column is a footnote
A block that begins under a separator SHALL have the role `footnote`, down to the footer of the page and within the
separator's column. A separator is a drawn horizontal line of 40 points to 40 % of the page's width that no other line
touches, at the left edge of the text under it, where that text opens with a number set smaller than the word behind it, or
with a sign or a number in brackets in smaller type than the text above. The small number may
touch the word, stand in brackets, or stand on the line above its note.

#### Scenario: Numbers in a column of their own
- **WHEN** the numbers 8 to 10 stand in a narrow column beside their notes, under such a line
- **THEN** the numbers and the notes are footnotes

#### Scenario: The list of documents on a cover
- **WHEN** "Zie:" and a list of documents stand in small type under such a line
- **THEN** they are body

#### Scenario: An underlined passage
- **WHEN** a line of the text is underlined and "1. De wet" stands under it in the type of the text
- **THEN** it is body

#### Scenario: The date of a cover
- **WHEN** "25 juillet 2024" stands under such a line in one type, smaller than the title above it
- **THEN** it is body

#### Scenario: Figures of a chart
- **WHEN** small figures stand beside larger words under no such line
- **THEN** they are body

### Requirement: Notes that run on are footnotes
Text under a separator that opens with no mark SHALL have the role `footnote` where a separator in the same place and of the
same length stood above notes on the page before, the type under it is that of those notes, and it is smaller than the text
above it. Where several lines stand above notes, the notes belong to the nearest.

#### Scenario: A page that opens its notes in the middle of note 3
- **WHEN** a page ends in note 3, and the next page sets the rest of its sentence and note 4 under the same line in the same type
- **THEN** the rest of note 3 and note 4 are footnotes

#### Scenario: A page without notes stands between
- **WHEN** small text stands under such a line and the page before has no notes
- **THEN** it is body

### Requirement: The role of a footnote changes nothing else
The text, the place, the anchor and the language of a footnote SHALL be those it would have as body. Where a version starts and ends,
the amendments, the search, the citations and the checks SHALL take a footnote as they take body text; the
checks SHALL keep a list of these roles of their own. The comparison and the counts of changes leave footnotes out.

#### Scenario: A version that ends with a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is found and read up to that note

#### Scenario: A note on an amendment sheet
- **WHEN** a note stands under the text of an amendment
- **THEN** the amendment is read as before, and the note is its footnote

#### Scenario: A reader looks for the words of a note
- **WHEN** a word that stands only in a note is searched
- **THEN** the note is found, and its link opens the document at the note
