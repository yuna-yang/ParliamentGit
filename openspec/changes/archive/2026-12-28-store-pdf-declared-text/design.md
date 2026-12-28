## Context

pdfminer passes marked content to the device (`begin_tag`, `end_tag`) but does not resolve a property list given by
name, and pdfplumber's device keeps no stack. The reader already has its own interpreter and device
(`legislation.pdftext._painting`) that drop unpainted letters.

A read-only survey of the 4,103 stored PDFs of legislature 56 (`var/probe/pdf5_survey.py`, not committed) found
994,373 sequences with `/ActualText`, all tagged `Span`, all inline, all UTF-16BE, none crossing lines, none nested in
another with declared text, 886 with no glyph in them, 16,230 inside a form. 989,313 hold one glyph and declare one
character.

## Goals / Non-Goals

- Goals: store the declared text; keep glyph geometry so lines, columns and paragraphs are found as before; never
  lose text to a broken declaration.
- Non-goals: `/ActualText` of structure elements (tagged PDF); any change to `crosscheck/`; changing how
  `flow()` joins lines.

## Decisions

- **Where**: the interpreter resolves a named property list against the page's (or form's) `/Properties` and hands the
  value to the device. The device keeps its own stack of open sequences and the list of the page's glyphs, painted or
  not; the text is applied when the sequence ends. A sequence that never ends is never applied. A form cannot end a
  sequence opened outside it.
- **Any tag** with `/ActualText` counts, as PDFium does, not only `Span`.
- **Nested**: the inner sequence is applied first, so the outer one, which declares the text of all it holds, wins.
  PDFium takes the inner one (checked on a synthetic page); no file of legislature 56 nests them.
- **Decoding**: strict (UTF-16BE or UTF-8 with its mark, else PDFDocEncoding; language escapes removed), then NFC, so
  a declared "e" + combining accent is the one character the glyph already gives. pdfminer's `decode_text` drops bad
  bytes silently and is not used.
- **Placing**: as many characters as glyphs: one for one, each glyph keeps its box. Otherwise the box that holds the
  painted glyphs is divided evenly among the declared characters along the baseline (PDFium divides it too), and a
  declared space is a character of its own, never part of a word.
- **Invisible characters** over a space glyph: the Chamber's files set such a space where the next letter stands, so
  storing a space there splits a word ("https://ilga .org"). The glyph is left out; the invisible character itself is
  not stored, as it prints nothing.
- **Hyphens**: "-" declared as U+00AD (238 line ends) or U+2011 (7,357 places) stays "-". Storing the declared
  character would make `flow()` put a space inside a word broken at a line end and hide "-" from the patterns of the
  readers that follow. The opposite declarations (U+00AD or U+2011 glyphs declared "-") are applied.
- **Refused** (the glyphs keep their text; one logged warning per file): not a string; empty; bytes that do not
  decode; U+FFFD, private, unassigned or surrogate characters; direction overrides; nothing visible declared over a
  visible glyph, or under half of the glyphs' letters and digits; one for one, fewer glyphs that show something than
  before (so no single printed letter is lost: the only declarations of legislature 56 that do this, four in
  56K0449001, declare a space over a glyph that reads " ." and show nothing at all); more than 32 characters
  plus 4 per glyph (a string over 8 bytes per such character is not even decoded); unequal
  counts across lines or with only some glyphs painted; a sequence that never ends; a named list the page does not
  hold. One bad sequence must not lose the file (56K1619001 and 56K1620001 each hold one that declares U+FFFD).

## Risks / Trade-offs

- A wrong declaration within these limits is stored: it is what the file says (the rule of this item).
- With another number of characters than glyphs, which glyph stood for which character is not known: there only the
  rule of half the letters and digits (and something visible) protects the glyphs' text.
- A sequence with no glyph (886 in legislature 56) has no place for its text and stores nothing, as before.
