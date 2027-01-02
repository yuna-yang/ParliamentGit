## Why
Found in the launch review of 2 January 2027 and seen in a real browser: after the Back button on a comparison the View controls did nothing and showed "both" while removed words stayed hidden, and the list of versions named another version than the text. The library restored a saved copy of the page, in which the controls are dead.

## What Changes
- Back and Forward load the page of the address again instead of restoring a copy.

## Impact
- Specs: compare-island
- Code: one setting in the two comparison templates
