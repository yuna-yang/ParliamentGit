# Proposal

## Why

A reader can find a dossier only by words of its Dutch title. The text of the bills is stored for the dossiers that list an adopted text (378 of the 1,961 dossiers of legislature 56 in the local database on 2026-12-25), so even a search inside the stored text would miss most pending bills. And the subject the Chamber prints on a dossier page (its Eurovoc main descriptor, on 738 of the 1,963 stored dossiers) is kept but leads nowhere.

## What Changes

- **Texts of pending bills.** `import_texts <legislature> --scope main` also brings in the main document of every dossier whose main document has no current stored text, under the rules of the existing step (bounded fetcher, one request per pause, size and page limits, one document per transaction, resumable, JSONL log, error exit when something could not be read, case-file dossiers untouched). Bills first, then other proposals, then everything else; newest dossier first inside each group. Before starting it prints how many documents it will request and how long that takes. `--limit` is then the number of requests of the run. The default scope is unchanged.
- **Search.** A new page `/search/` searches the Dutch titles of all dossiers and the stored paragraphs. A result is a passage: the paragraph with the query words marked, its language as stored, the dossier and the document, whether the document holds a version of the text found by software, and a link to that paragraph on the document's text page. Filters: language, type of main document, printed status, and titles or texts only; twenty to a page; at most 1,000 results. Every page states first what is searched and what is not, counted from the database. Query: words (all must occur), "a phrase", -excluded, OR between groups of words; an empty, too short or too long query is explained or refused.
- **Two back ends behind one function.** On PostgreSQL: one row per body paragraph in a new table with a `tsvector` built in the text search configuration of the paragraph's language (dutch, french, german, simple when the language is not determined), a GIN index, ranking, and the marked passage from `ts_headline`. Filled by `manage.py build_search_index` (one document per transaction, resumable, reports progress) and kept current when a text is stored. On SQLite: a deliberately simple search with LIKE on the same tables, labelled as such on the page. The page says when stored texts are not in the index yet.
- **Topic pages.** `/topics/` lists every Eurovoc main descriptor the Chamber prints with its number of dossiers and states the coverage; `/topics/<descriptor>/` lists the dossiers with type, printed status, last calendar line and whether a comparison exists. The dossier overview links its descriptor. Nothing is translated, merged or inferred.
- The start page and the header lead to the search and to the topics; the list on the start page keeps its own filter by title words or number, because the counts of the legislature's overview link to it.

## Capabilities

### New Capabilities

- `text-search`: the search page, its query language, the two back ends, the index and its command.
- `topic-pages`: pages built from the main descriptor printed on the dossier page.

### Modified Capabilities

- `bulk-document-text`: the main document of every dossier on request (`--scope main`), its order, its announcement and its limit.
- `dossier-reader`: the start page and the header lead to the search and the topics; the dossier overview shows the printed descriptors.

## Impact

`legislation/models.py` and one migration (a new table, one column on the small table of document texts, a GIN index on PostgreSQL only), new `legislation/searchindex.py`, `legislation/handlers.py` (two lines), `legislation/bulktexts.py` and its command, new `legislation/management/commands/build_search_index.py`, new `reader/search.py` and `reader/topics.py`, `reader/views.py` (dossier overview, start page), `reader/urls.py`, templates and CSS, tests, README, deployment notes, development plan. No new dependency. Requests to the Chamber's site only through the existing fetcher, and only when the operator runs `import_texts`.
