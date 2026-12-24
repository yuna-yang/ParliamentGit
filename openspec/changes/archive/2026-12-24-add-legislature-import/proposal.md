## Why

The site held two dossiers. A site people can browse needs the whole current legislature as a base. The dossier page of every bill is machine-readable with the existing parser; what needs an editor (text versions, vote links) stays with the case files.

## What Changes

- `manage.py import_legislature <n>`: reads the dossier page of every number of a legislature from the Chamber's site through the existing fetcher (one request per pause the site asks for) and the existing importer. Resumable; never touches a dossier an editor built; stops by itself at the end of the numbering, when the site is in trouble, or when it answers with something that is not a dossier page.
- The start page lists dossiers newest first, fifty to a page, with a filter by words of the title, dossier number or code, legislature, and "only with text compared".
- The page parser accepts a main document the page prints as "(niet beschikbaar)" (met on 56K0004).

## Capabilities

### New Capabilities

- `legislature-import`: bulk reading of dossier pages.

### Modified Capabilities

- `dossier-reader`: the start page is filtered and paged.
- `source-ingestion`: a main document printed as not available is accepted without a link.

## Impact

`sources/bulk.py` and its command (new), `sources/importer.py` (hook before writing; any parser exception becomes an unreadable page), `sources/fetch.py` (status on errors), `sources/fiche.py` (parser 0.3), start page view and template, container files (a volume for the run log), tests.
