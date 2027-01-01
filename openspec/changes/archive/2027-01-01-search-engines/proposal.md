# What search engines are told

## Why
The owner wants the site kept out of search engines until the trial ends. After that a searcher should find a bill by what it is about: the title of its page was only its code, many dossiers were reached only through 40 pages of a list, and one page had several addresses.

## What Changes
- One setting, `SEARCH_ENGINES`, off by default: every answer asks not to be listed. The guide says that the owner switches it on, and when.
- `robots.txt`, a sitemap, one main address per page, `noindex` on search results, filtered lists, the report form and the cite pages.
- Titles that start with the bill, a description on the start page and on dossiers, an icon.

## Impact
- Specs: search-engines (new)
- Code: `reader/findable.py`, `reader/templatetags/titles.py`, templates, `parliamentgit/settings.py`, `reader/readiness.py` (note I003)
- No migration, no change of stored data, no change of a reader or check version.
