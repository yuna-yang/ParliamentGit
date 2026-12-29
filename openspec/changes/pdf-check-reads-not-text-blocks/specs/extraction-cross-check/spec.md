## MODIFIED Requirements

### Requirement: The second reading of a PDF gives the painted letters once
The second reader of a PDF (PDFium) SHALL give, for each page, only the letters PDFium's own data shows to be painted,
each once: a letter in text render mode 3, a letter whose box centre lies outside the page's crop box, and a letter
whose text object is clipped or is painted near white or not opaque, and whose hiding leaves every pixel of its box
unchanged when the page is rendered, SHALL be left out, each counted by its reason; of letters of the same character
whose boxes overlap by at least 80 % of the smaller one, only the first drawn SHALL be kept, the letters PDFium gives
for one glyph (a ligature) never counting as copies of each other. A
glyph PDFium marks as having no Unicode value SHALL NOT be given as a letter. PDFium's right-to-left handling loses
that mark, so a character without it whose bidirectional class is right to left (R, AL, or ON for a letter) SHALL NOT be
given as a letter either when PDFium gives no Unicode value for another character of a font of the same name in the
file. PDFium's mark of a hyphen at a line end
(U+0002) SHALL end the line. No rule of the first way's reader SHALL be imported or copied.

#### Scenario: A clipped passage of a pasted annex
- **WHEN** a page holds black letters in render mode 0 that lie outside the clipping path in force, in the page or in a form XObject
- **THEN** the second reading leaves them out as not painted, and the letters of the page that are shown are kept

#### Scenario: White letters
- **WHEN** a page holds white letters on the white page and white letters on a dark filled shape
- **THEN** the second reading leaves out the first and keeps the second

#### Scenario: A page drawn twice on the same spot
- **WHEN** the same letters are drawn again over the letters already drawn
- **THEN** the second reading gives them once, and counts the copies

#### Scenario: A ligature
- **WHEN** a word holds a glyph PDFium gives as two letters with the same box ("ff")
- **THEN** both letters are kept and no spot of overlapping letters is found

#### Scenario: A hyphen at a line end
- **WHEN** PDFium writes U+0002 for a hyphen at a line end with no line end after it, and an amendment heading follows on the next line
- **THEN** the heading counter finds the heading at the start of a line

#### Scenario: A glyph number that falls on a right-to-left letter
- **WHEN** a font without a character map shows glyph 1658, which PDFium gives as an Arabic letter without its mark, beside glyphs PDFium marks
- **THEN** the second reading does not give it as a letter, and counts it among the glyphs without a letter or in the not-text area it lies in

#### Scenario: A right-to-left letter of a font that gives its letters
- **WHEN** every character PDFium gives of a font has a Unicode value
- **THEN** its right-to-left letters are kept

### Requirement: pdf-text leaves coded passages and overlapping layers apart, with no share tolerance
The check "pdf-text" SHALL leave out of both counts the area of every stored block of kind `not-text` (a passage whose
font gives no letters, with its area in the coordinates of every stored block: points, x from the left and top from
the top of the page as the first way gives it, turned by /Rotate), whatever the block's margin flag and language, never
counting its reason as stored text, and the font codes "(cid:N)" of texts stored by earlier readers, and
SHALL leave out of the second reading the glyphs PDFium marks as having no Unicode value. Letters and digits PDFium
reads with a Unicode value inside a `not-text` area SHALL count as letters only the second reading gives. A page with
such a passage (a stored line with font codes or with the mark U+FFFD of missing letters, a glyph without a letter in the
second reading, or a `not-text` area) is a coded page. The areas that are page headers or footers (the block's margin
flag) SHALL be counted apart. A row with
coded pages and no letter left to compare on any page SHALL be not comparable, reason class `coded-font`; otherwise
the rest SHALL be compared and the coded pages named. A stored body line that does not stand as one run and whose
share of its block's height (each printed line of a block, from the top, an equal share) meets a spot where PDFium's
boxes of different letters overlap by at least a tenth of the smaller box SHALL be counted apart, as layered; a pair
of letters of which one does not read across the page as stored (its baseline, turned by /Rotate, more than 1 degree
off the page's width) SHALL mark no spot and SHALL be counted;
a row whose only differences are layered lines SHALL be not comparable, reason class `overlapping-layers`. A letter and
the two glyphs just before it in PDFium's order SHALL NOT mark a spot. Each cell of a stored table row (cells held apart by a
tab) SHALL be looked up as its own run. The share of
characters and of lines that may differ within the tolerance SHALL be 0 until a residual with a named, measured cause is
set.

#### Scenario: A coded annex beside ordinary text
- **WHEN** some pages of a document are in a font that gives no letters and the stored text marks their area as not-text, and the other pages read the same in both readings
- **THEN** the row agrees, and its detail names the coded pages and the letters left out

#### Scenario: Readable letters in an area marked as not text
- **WHEN** PDFium reads letters with a Unicode value inside the area of a stored block of kind `not-text`
- **THEN** the row disagrees, and its summary says how many such letters the second reading reads there

#### Scenario: A turned page
- **WHEN** a page is turned by /Rotate or its MediaBox does not start at 0 0
- **THEN** the spots of overlapping letters and the `not-text` areas are placed where the stored blocks place the same letters

#### Scenario: Every page coded
- **WHEN** every page with text is in a font that gives no letters
- **THEN** the row is not comparable with the reason class `coded-font`

#### Scenario: Two layers of text
- **WHEN** two texts are drawn over each other and the stored lines there do not stand as runs in the second reading, and nothing else differs
- **THEN** the row is not comparable with the reason class `overlapping-layers`

#### Scenario: A spot on one line of a long block
- **WHEN** a stored block holds a line over two texts drawn over each other and, far above it in the same block, a line that does not stand as one run
- **THEN** the first line is counted as layered and the other apart, and the row disagrees

#### Scenario: Two texts drawn over each other in text set sideways
- **WHEN** a block of text set sideways holds a line over two texts drawn over each other and a line beside it that does not stand as one run
- **THEN** no spot is given for those letters, they are counted, and both lines are counted apart

#### Scenario: A page number drawn half over the footer
- **WHEN** the page number is drawn a little below the last word of the footer, so that their boxes overlap but no centre lies in the other's box
- **THEN** a spot of overlapping letters is found there

#### Scenario: A kerned pair
- **WHEN** an italic "ij" is set so tight that the j reaches over the i
- **THEN** no spot of overlapping letters is found

#### Scenario: A table row
- **WHEN** a stored table row holds its cells apart by a tab and the second reading gives the cells in another order
- **THEN** every cell of 8 letters or more stands as its own run and the row is not counted apart

#### Scenario: One line of two columns
- **WHEN** one stored line of a long document does not stand as one run and nothing explains it
- **THEN** the row disagrees: there is no share tolerance

#### Scenario: A line with letters missing
- **WHEN** a stored line holds U+FFFD where its font gives no letters and the rest of the line reads the same in both readings
- **THEN** the row agrees and counts the line among those with glyphs that have no letter

#### Scenario: A page footer in a font that gives no letters
- **WHEN** a not-text block has the margin flag
- **THEN** its area is left out as any other, and the detail counts it apart as a header or footer
