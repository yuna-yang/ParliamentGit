## Why

A reader who finds a paragraph, a change or a vote on this site cannot yet quote it in a way a third person can check: there is no reference to copy, a link copied from the comparison does not reopen the selected change, the JSON interface returns every dossier in one unpaged answer and has no lists for documents, versions, votes or members, and there is no file a researcher can load into a spreadsheet or a statistics package. Work item 20 of `docs/DEVELOPMENT-PLAN.md` closes these four gaps with stored facts only.

## What Changes

- **Cite.** A "Cite" control on every paragraph of a document text page (its own small page), on the selected change of a comparison and on every roll-call vote (a `details` element). The reference is built on the server from stored facts only: Chamber document number, title as printed, page of the PDF and the paragraph anchor, language, official URL, the date the stored copy was retrieved, the snapshot digest (12 characters in the sentence, the full value beside it and in the machine formats), and this site's link; the release that froze the same fact is named when one exists, otherwise the reference says it points to a working copy. Wording in English, Dutch and French, plus BibTeX and CSL-JSON written with the standard library. A change between versions found by software says so in every format. It works without JavaScript; a button that copies to the clipboard is added by a small static script (no inline script, same content security policy).
- **Links that restore a comparison.** The comparison page accepts `row` and `change` and shows the selected change beside the comparison on a full page load; with HTMX, selecting a change puts that address in the address bar. An unknown or repeated parameter name is refused with 400 instead of showing the default comparison. A link may carry `engine` (the comparison software's version); when it differs from the running one, the selected change is not shown and the page says why (404).
- **Release-pinned comparison.** `/r/<n>/d/<code>/compare/` and `/r/<n>/d/<code>/compare/change/` take the same parameters and compare the texts frozen in release `<n>`, read only from its payload. The working comparison shows this permanent link when the latest release of the dossier froze exactly the texts being compared. The pinned detail of a change shows the words, where they are printed and the paragraph in every frozen version; it does not match amendments (stated on the page).
- **Paged JSON.** Five list endpoints with a fixed order, `page` and `page_size` (default 50, largest 200), `count`, `next` and `previous`: dossiers of a legislature, documents of a dossier, text versions of a dossier, roll calls of a dossier with ballots, members of a legislature as printed. Malformed, unknown or too large paging parameters are refused with 400; a page past the end is 404. Existing endpoints keep their output; the index lists the new ones.
- **CSV downloads.** `/downloads/` lists one CSV per table (dossiers, documents, text versions, roll calls, ballots, and the paragraphs of one dossier), each streamed by a view, UTF-8 with a header row, ISO dates, the official URL and snapshot digest on every row, and a column saying whether the row was read by software or entered by an editor. The page prints a data dictionary generated from the same column definitions the export uses, and the terms: official acts carry no copyright in Belgium; the licence of the site's own compilation is a setting (`DATA_LICENCE_NAME`, `DATA_LICENCE_URL`) and the page says "licence not yet chosen by the publisher" until the owner sets it. Cells that begin with `=`, `+`, `-`, `@`, a tab or a carriage return are written with a leading apostrophe.

Not in this change: embeddable cards, DOI registration, Parquet, e-mail, a CSV of every paragraph of the whole collection (see design).

## Capabilities

### New Capabilities

- `citations`: formatted references for a paragraph, a change and a roll-call vote, from stored facts only.
- `data-downloads`: CSV files per table with a data dictionary and terms of reuse.

### Modified Capabilities

- `text-compare`: the comparison is fully addressable (selected change in the address; unknown parameters refused).
- `releases-api`: a comparison pinned to a release; paged list endpoints.

## Impact

New `reader/citation.py`, `reader/static/reader/cite.js`, templates `reader/_citation.html`, `reader/cite.html`; `reader/views.py`, `reader/urls.py` (one route), templates of the document, comparison, change and votes pages; new `releases/frozen.py`, `releases/lists.py`, `releases/datasets.py`, `releases/downloads.py`, templates `releases/compare.html`, `releases/change.html`, `releases/downloads.html`; `releases/urls.py`, `releases/views.py`, `releases/export.py` (two helpers split out, output unchanged); `parliamentgit/settings.py` and `.env.example` (two optional settings); `docs/API.md` (new), `README.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md`. No model or migration change, no new dependency, no request to any outside site.
