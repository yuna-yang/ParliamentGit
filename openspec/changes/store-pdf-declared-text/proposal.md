## Why

The Chamber's PDFs declare the text of many glyphs (`/Span <</ActualText ...>> BDC ... EMC`), and the reader ignores
it: it stores what the font maps the glyph to. So "financiële" is stored as "financiele", words in small capitals get
the case of the letter shape, and a URL holds a space where the file declares a zero-width break. PDFium, the second
reader of the pdf-text check, applies the declared text, so these show as rows within tolerance (fix item PDF-5,
pattern T6b). The declared text is what the document says it holds: it is what should be stored.

## What Changes

- The PDF reader applies the declared text of every marked-content sequence with `/ActualText` (inline or a named
  property list, in forms too) to the glyphs inside it, in their place, keeping their boxes.
- Declared text that prints nothing is not stored as a character: a space glyph declared as a zero-width space,
  zero-width non-joiner or soft hyphen is left out; a space glyph declared as a control character keeps its space.
- A printed "-" declared as a soft or non-breaking hyphen stays "-" (the same printed hyphen; the difference is where
  a line may break).
- A declared text that cannot be read, or that would take away the text of its glyphs, is refused: the glyphs keep
  their own text and the refusal is logged with the file, page and reason.
- `EXTRACTOR_VERSION` becomes `pdftext-0.7`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `document-text`: new requirements for the declared text of glyphs.

## Impact

`legislation/pdftext.py`, its tests and `tests/pdf_builder.py`; every stored text is out of date until read again
(the import commands already re-read a text whose version is not current). `crosscheck/` is not changed. No new
dependency, no migration.
