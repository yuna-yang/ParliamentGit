## MODIFIED Requirements
### Requirement: The second reading of a PDF gives the painted letters once
The second reader of a PDF (PDFium) SHALL give, for each page, only the letters PDFium's own data shows to be painted,
each once: a letter in text render mode 3, a letter whose box centre lies outside the page's crop box, and a letter
that is not seen SHALL be left out, each counted by its reason. A letter is seen when the page, drawn without its text
object and the repeats of it, changes over at least half the height and half the width of its box; an image painted over it does not hide it. Of letters of the same character
whose boxes overlap by at least 80 % of the smaller one, only the first drawn SHALL be kept, the letters PDFium gives
for one glyph (a ligature) never counting as copies of each other. A
glyph PDFium marks as having no Unicode value SHALL NOT be given as a letter. PDFium's right-to-left handling loses
that mark, so a character without it whose bidirectional class is right to left (R or AL) SHALL NOT be
given as a letter either when PDFium gives no Unicode value for some other glyph of a font of the same name in the
file. Known limits: the neutral glyph numbers of the same run lose the mark as well, and one that PDFium writes as a
letter, a modifier letter or figures is still given, since nothing tells it from a real letter of such a font (it can
only count a letter too many, towards a disagreement). PDFium's
mark of a hyphen at a line end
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

#### Scenario: Two footers in one place
- **WHEN** a footer lies under a white box and another footer with some of the same letters is drawn on the box
- **THEN** the second reading gives the letters of the footer that is seen, also those PDFium names the hidden one for

#### Scenario: A descender under the edge of a cover
- **WHEN** a cover hides a letter but for the end of its descender
- **THEN** the letter is left out as not painted
