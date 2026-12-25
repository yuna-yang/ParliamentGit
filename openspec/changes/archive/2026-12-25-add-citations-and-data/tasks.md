## 1. Citations

- [x] 1.1 Tests first: the reference of a paragraph, a change and a vote; five forms; working copy and release wording; software-found wording; 400 and 404 of the cite page; cite link on every block; no inline script
- [x] 1.2 `reader/citation.py`: one value, plain text in three languages, BibTeX, CSL-JSON
- [x] 1.3 Cite page for a paragraph and the link beside every anchor; details on the change detail and on each roll-call vote; `cite.js`

## 2. Links that restore a comparison

- [x] 2.1 Tests first: selected change restored on the comparison page; pushed address; unknown and repeated parameters 400; engine mismatch 404; existing behaviour kept
- [x] 2.2 Query reading in one function; comparison page shows the selected change; HTMX pushes the address
- [x] 2.3 Tests first, then `releases/frozen.py` and the release-pinned comparison and change pages; permanent link on the working comparison only when the release holds the same texts

## 3. Paged JSON

- [x] 3.1 Tests first: each list, order, `next` followed to the end, bad paging 400, page past the end 404, POST 405, existing endpoints unchanged
- [x] 3.2 `releases/lists.py`, routes, index entries; export helpers split out with unchanged output
- [x] 3.3 `docs/API.md` with one example per endpoint taken from a real answer

## 4. CSV downloads

- [x] 4.1 Tests first: header equals dictionary, a row per record with URL and digest, origin column, formula guard, paragraphs need a dossier, licence placeholder and configured licence
- [x] 4.2 `releases/datasets.py` (one definition), streaming views, downloads page with dictionary and terms, settings

## 5. Checks and documents

- [x] 5.1 Full test suite, `openspec validate add-citations-and-data`, `makemigrations --check --dry-run`
- [x] 5.2 Run on the local database: cite pages, restored and pinned comparison, each list, each CSV (rows, seconds, bytes), whole-collection paragraphs measured
- [x] 5.3 `README.md` (status, layout, "Verified"), `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md` row 20, `.env.example`
