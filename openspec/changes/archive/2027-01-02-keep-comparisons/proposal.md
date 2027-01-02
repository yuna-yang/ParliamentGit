## Why
The comparison of a large bill takes several seconds of processor time (measured 2 January 2027: 8 to 11 s for 56K909 and 56K1489 on the authoring computer), and it was made again for every change a reader opened and for every reader. The server has two worker processes, so a few such requests held up the whole site.

## What Changes
- Each worker process keeps the 32 comparisons it made last in its memory, keyed on the paragraphs of both versions.
- Readers who ask for the same comparison at the same time wait for one computation.

## Impact
- Specs: text-compare
- Code: `reader/compared.py` (new), `reader/views.py`. What is shown does not change; no stored data changes.
