# Pages fit a phone

## Why
On a screen 375 pixels wide, several pages were wider than the screen (measured on 2 January 2027): the comparison and the dossier 685 pixels, a document's text 835, the members 656, the search 442, the downloads 407. Controls and four of the six change counts ran off the edge. At 200% zoom on a computer the comparison and the dossier ran over too.

## What Changes
- The table of change counts has one line per count and one column per language, so that it fits.
- A choice list and a form field are never wider than the page; a long address or a row of dots breaks.
- A table that stays wider than the page scrolls in a box of its own, which has a name, can be reached with the keyboard and shows a shadow at the edge that hides columns.
- No wording of a note, a source or a limit changes. In the table of counts, the heading of the first column is "Paragraphs" instead of "Language".

## Impact
- Specs: dossier-reader
- Code: `reader/static/reader/site.css`, `reader/changes.py`, templates with tables in `reader/` and `releases/`
- No migration, no change of stored data, no change of a reader or check version, no change of an address.
