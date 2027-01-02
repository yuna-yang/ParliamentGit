## Why
Facebook, newsletters and advertising programs add their own mark to an address (`fbclid`, `utm_source`). Comparison, search, recent changes, checks and downloads refused it as an unknown parameter, so a shared comparison opened as an error page.

## What Changes
- Marks of a fixed list of other sites are left aside wherever a query string is read. Every other unknown name is still refused.

## Impact
- Specs: text-compare
- Code: `reader/views.py`; docs: `docs/API.md`. No stored data changes.
