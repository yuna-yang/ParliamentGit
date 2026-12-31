# Ends of a text that would be missed without a sign

## Why
A second page check found the 27 new texts right, and tried the rules behind them on altered copies of real documents. In four committee reports the base text ran on to a later section when the next heading was not in capitals, and the check gave no answer of its own for reports, so nothing showed it. Names without a party closed no text, and tables were told by one number set on ten documents.

## What Changes
- The base text of a report ends at the section numbered right after its own, in capitals or not; without it no version is stored.
- The check reads the text of a report by its recitals A, B, C and requests 1, 2, 3.
- Names under a date in both languages close a text without party or bracket; a second text or an annex that opens a page behind it ends it too, in finder and check by patterns of their own.
- Tables behind a text need a second mark besides the share of figures.
- "Eerste aanpassing van de Middelenbegroting" is a title and no division.

## Impact
- Specs: detected-versions, extraction-cross-check
- Code: `legislation/stagefinder.py` (`stagefinder-0.7`), `crosscheck/bounds.py` (`article-run-0.6`, `alignment-0.8`, `request-run-0.1`), `crosscheck/rules/bounds.py` (`bounds-rules-0.7`), `crosscheck/about.py`
- No migration. Rebuild: `find_versions`, `build_change_summary`, `read_discussion`, `cross_check`.
