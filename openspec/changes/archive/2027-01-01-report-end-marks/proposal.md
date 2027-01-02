# Two marks at the end of a report's requests

## Why
An independent reader found two gaps on altered copies of committee reports; no stored document shows them. A page number between the last request and a numbered paragraph behind it made the check take that paragraph for text, as the finder does, without a sign. And a request in the middle of a list that ends in "etc." ended the check's run there, so a right text lost its second method.

## What Changes
- A page number, a note or a closing quotation mark does not hide the full stop that closes the requests.
- A full stop closes the list of requests only when no request behind it, before the next section, still ends with a semicolon.

## Impact
- Specs: extraction-cross-check
- Code: `crosscheck/bounds.py` (`request-run-0.2`)
- No migration. `cross_check 56 --check version-bounds`.
