## Context

pdfminer writes "(cid:N)" for a glyph it can give no character. The check side of item PDF-7 is already written and
fixes the shape of the stored record: one `TextBlock` per area, `role = "not-text"`, the area in `x0, top, x1,
bottom` in pdfplumber's frame, the reason as its text, never compared as text. It counts a readable letter or digit
whose centre lies inside such an area as a disagreement.

## Decisions

1. **What is unreadable.** A painted glyph whose text is still "(cid:N)" after the declared text (ActualText) is put
   in place. "No ToUnicode map" alone is no sign: a font with a character map of its own gives letters.
2. **Areas hold no readable letter.** Lines of a paragraph that hold no readable letter, figure or sign (punctuation
   does not count) are not body text; their glyphs are joined into areas. A glyph or an area joins the area before it
   only while the union holds the centre of no readable letter or figure. In a line that also has readable words the
   words stay, "�" marks each gap, and the gap's area follows the block. So the line "de � wet" is never stored as
   "de wet".
3. **A document with nothing but not-text is stored**, not refused as a scan: it has a text layer, and the reader is
   told what could not be read.
4. **Blank glyphs are spaces.** Word's layout engine draws its space glyph from the same fonts; without this a coded
   word space would be a "passage that could not be read". The sign is the empty outline in the embedded program.
5. **Wingdings and Symbol by outline, not by glyph number.** The embedded subsets have no character map and a subset
   may renumber glyphs, so a glyph is known by the SHA-256 of its outline (a composite glyph: by those of its parts),
   compared with the outlines of `wingding.ttf` and `symbol.ttf` 5.01 for the codes of the tables. Only digests are
   in the repository. The name of the font is not asked: producers call embedded subsets "CIDFont+F3", and an
   outline that is byte for byte that of the Wingdings or Symbol glyph is that glyph. The tables: Unicode WG2 N4384 (L2/12-368, 2012) for Wingdings; Unicode's Adobe Symbol mapping
   (version 1.0, 2011) for the Symbol bullet and minus sign (the dash of its lists).
6. **Plain characters.** The tables give pictographic code points that readers' fonts often lack (U+2B9A, U+1F87A).
   The plain character of the same kind is stored: bullet shapes as "•", boxes as ☐ ☒ ☑, arrows as "→" "←", ticks
   and crosses as ✓ ✗. The fix plan named bullets and check boxes; arrows are kept apart from bullets because an arrow
   can stand inside a sentence, where a bullet would change what it says.
7. **One rule for consumers.** A not-text block is not a paragraph: it is no unit of the comparison, the version
   finder, the passage finder, the search or the citations. It is shown where it lies (document page, XML, passage
   page, API) or listed beside what was compared. A comparison with such a passage never says "no difference" without
   qualification, and its paragraphs are not counted (the existing `not_counted` reason, as for an annex).
8. **No sentence across a gap.** A vote sentence is not carried on past a not-text block; an amendment with a not-text
   block inside it is not read.
9. **One notice for what follows each other.** The document page gives one notice for the areas of a page that
   follow each other with the same reason, across bands and columns; each keeps its anchor. The XML and the API give
   each area.
10. **`ChangeSummary` keeps its version.** The counting rule differs only for versions with not-text blocks, which
   exist only after a text is stored again, and then its rows are gone with the stages.

## Limits

- A font whose ToUnicode table gives private-use characters (56K1641001, a whole form in "\uf052\uf049\uf041")
  has a table, so the rule of this change does not cover it: it is stored as before. Reading the code minus F000 would
  be a guess about the font; marking it as not text is a choice for the owner.
- Calibri, Cambria and Source Sans Pro passages stay unread (no optical character recognition here).
- Only TrueType programs of CID fonts are read for outlines; an unreadable glyph of another font stays not text.
- Wingdings 2 and 3 and Webdings have other tables and are not mapped.
- An article heading in a font without letters is not found: a passage under the heading before it runs on to the
  next readable heading, as it did when the heading was stored as codes.
- A coded header or footer is a not-text block too, so an amendment sheet with one would have its open amendments not
  read. The 50 stored PDFs of legislature 56 with such areas are reports, bills and member
  bills; none is an amendment sheet (2026-12-29).
- Until PDF-7 is merged, `crosscheck.rules.text` counts the reason's letters as stored text on the pages concerned.
