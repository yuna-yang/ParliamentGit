## Why

An amendment sheet of legislature 56 prints up to 12 names under one amendment. The reader took at most 8 lines, so
the ninth name was left in the justification and the whole amendment was refused: 170 of the 523 amendments not read
(cross-check, work database, 2026-12-31). One misprinted name line ("Philippe Goffin MR)", "Pierre-Yves Dermagne (PS))")
or a name with an elided particle ("Roberto d'Amico") also dropped every name printed above it, and in five amendments
the last words of a sentence that end on a bracket ("Geneeskunde van België (KAGB).") were stored as a signature.

## What Changes

- All name lines that close a paragraph are signature lines, however many there are.
- A name line whose bracket is misprinted, or whose name has an elided particle, is a signature line when the label in or
  beside the bracket is one the same sheet prints correctly under another name, or when the line stands between two name
  lines. No list of groups is kept.
- A line that ends a sentence (full stop, semicolon, closing quotation mark) is no signature line, and neither is a name
  line under an unfinished sentence of the same paragraph.
- A line under the names that holds no letter or digit is left out.
- Names that close the paragraph in which the target stands are signature lines, as under any other paragraph.
- A paragraph is a minister's signature only when a name follows the title, or the title ends on a comma: a sentence that
  opens with "De minister" stays in the justification (four amendments).
- An amendment whose text still holds a line that reads like a signature is not read, with that line as the reason.
- **Changed definition:** names printed between a heading and its target are signature lines of that amendment. Before,
  they made the amendment not read.
- Reader version amendments-0.4: every sheet is read again.

## Capabilities

### Modified Capabilities
- `amendments`: which printed lines are signature lines.

## Impact

`legislation/amendments.py`; tests; README, development plan, API example. The stored sheets are read again by
`import_amendments`, without a request to the Chamber's site, then `match_names`. No migration.
