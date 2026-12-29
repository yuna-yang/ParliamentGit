# Design

## The false letters

Measured on 56K1328001 (pypdfium2 5.16.0): in `FANBIN+SourceSansPro-Regular`, a font without a character map, PDFium
flags 12,612 characters as having no Unicode value and 104 not: 16 times U+067A (glyph 1658) and small glyph numbers
beside them. A synthetic PDF with the font of the tests gives the same: glyph 1658 alone is not flagged, neighbouring
neutral characters lose the flag and are mirrored ("(" as ")"), digits keep it. PDFium adds the characters of a
right-to-left run through a path that replaces the character's type, and with it the mark.

Decision: a character with no mark is a glyph number when (a) it reads right to left (Unicode bidirectional class R or
AL) and (b) PDFium gives no Unicode value for some other character of a font of the same name (the subset's tag
included) somewhere in the file. The file is scanned for (b) only when a page holds a
candidate for (a), which no ordinary page of a French, Dutch or German text does.

Rejected: dropping Arabic script by name (a rule about one glyph number, not about the cause); ignoring readable
letters inside `not-text` areas (would hide text the first way drops); reading the font's maps with pdfminer (the first
way's reader); every flagged code point of the font as unmapped (a font with a partial map would lose real letters).

Limits: a real right-to-left letter of a font with a partial map would be left out of the second reading; if the first
way stores it, the row disagrees (visible, not hidden). A font whose only glyph in the file is such a number stays a
letter, and the row disagrees. So does a neutral glyph number beside it that PDFium writes out as figures (glyph 189,
"½", comes out as "1⁄2" without the mark; reproduced with the builders, seen in no document): the neutral characters
cannot be told from mapped ones by their own class.

## Not-text blocks

Both sides hold no text for an area: the stored block holds the reason (never counted), the second reading leaves out
what lies in the area. The margin flag and the language of a block do not change what is left out: the check compares
per page, not per language, and a header or footer is compared on its characters alone. The margin flag only separates
the counts (`not_text_margin`) and words the summary.

U+FFFD (letters missing in a stored line) is named in the check's own module; nothing is imported from the first way.
"(cid:N)" is still taken out of stored lines: texts stored before `pdftext-0.8` hold it until they are read again.

## Added after the archive, before the review

A read-only probe of three documents with not-text areas in page margins (none among the 34 dossiers) found one readable
letter inside an area: 56K1368001 p. 139, the "3" of the footer's "3e", whose centre lies in the box of the raised glyph
without letters beside it. The stored text holds the "3". Decision: a readable letter of an area that the page's stored
text holds beyond the second reading outside the areas is matched with it; only the others count as letters only the
second reading gives. A test with that footer failed before. Limit: a line of the body with such a letter would not stand
as one run (none seen).
