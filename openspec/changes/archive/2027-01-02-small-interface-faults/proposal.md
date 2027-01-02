## Why
Small faults found in the interface review of 2 January 2027: on a phone, opening a change moves the reader past the end of the bill with no visible way back; a removed and an added word touch; the page asks the reader to select a marked word when nothing is marked; a screen reader may read a whole bill after every choice; there is no way to skip the header; tick boxes are 13 pixels.

## What Changes
- The explanation of a change links back to its place in the text.
- A gap stands between a removal and an addition.
- The hint about marked words shows only where words are marked.
- Only the line with the counts is announced when other versions are chosen, and the explanation of a change of the former comparison is cleared.
- Links to skip the header, and on a comparison everything before the text.
- Larger tick boxes and radio buttons; the explanation column keeps its scrolling to itself.

## Impact
- Specs: dossier-reader, change-detail, compare-island
- Code: the templates of the comparison (also of a release) and of a change, `base.html`, `site.css`, `change.js`
