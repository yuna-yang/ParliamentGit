# Design

## Context

Production is PostgreSQL 16; local runs and most tests are SQLite; CI runs the tests on PostgreSQL. The local database holds 1,164,686 text blocks (1,081,250 of them body paragraphs, 143 MB of text) in 1,250 document texts. Paragraphs are stored one printed line per line, so a word split at the end of a line is stored as `voor-` and `stel` (119,375 blocks hold at least one line-end hyphen).

## Decisions

### 1. Pending texts: a scope of the existing step, not a new command

`import_texts(..., scope="main")` builds a work list and then runs the same per-document function as the default scope, so every rule (archive first, size limit, one transaction, case-file check, stop rules, log) is the same code.

- **Work list.** Chamber main documents of the legislature whose text is not current (none stored, another extractor version, another address), of dossiers without case-file records. A main document that is current is counted as fresh without a log line.
- **Order.** (1) labels that start with `WETSONTWERP`, `WETSVOORSTEL` or `OVERGEZONDEN ONTWERP` (a bill sent over by the Senate), (2) other labels that start with `VOORSTEL` (resolutions, revisions of the Constitution, rules), (3) everything else (reports, lists, budgets, covers). Inside a group the newest dossier first: a pending bill of this year is asked for more often than one of the first weeks of the legislature. The rule reads the type label printed for the main document and nothing else.
- **Limit.** `--limit N` is the number of requests to the site in the run. A document served from the archive, one listed over the size limit and one without a file cost no request and are always gone through, so a run with a limit always makes progress (a limit on documents would be used up by the same unreadable scans on every run).
- **Announcement.** Before the first request the command prints the number of documents to obtain, split into those to be requested, those in the archive, those listed over the size limit and those without a file, and the duration: requests times (the pause plus a measured reading time per document, a named constant taken from the trial: 15 requests took 101 s from the first to the last, 7.2 s each, so 2.2 s beyond the pause).
- A pending dossier gets no version of its text: the version finder looks only at dossiers that list an adopted text. This is unchanged.

### 2. Search index: a separate table filled in batches, not a generated column

`legislation_blocksearch(block_id primary key → text block, config, vector tsvector)` with a GIN index on `vector`.

- **Why not a column on the block table.** A generated column rewrites the table of about 1.2 million blocks under an exclusive lock. A plain nullable column avoids the lock but is filled by updating every row (the table doubles in size until vacuumed) and is then read by every existing query of a block. A separate table is created empty, so the migration and the index creation take no time, and existing queries never read a vector.
- **Why in batches by command.** `build_search_index` indexes one document text per transaction (`INSERT ... SELECT to_tsvector(...)` inside the database), marks it with `DocumentText.search_version` and reports progress; stopped and started again it goes on with the documents not yet marked. `--rebuild` first forgets the marks, for a changed indexing rule. Storing a text (`store_text`) indexes it in the same transaction on PostgreSQL, so imports after the first build need no extra step. Rows of a replaced text go with their blocks (cascade).
- **`search_version` on the document text** (a table of a few thousand rows) is what makes "is everything indexed" a cheap question, asked on every search page.
- **Configuration per paragraph** from the stored language: nl → dutch, fr → french, de → german, not determined → simple (exact words, no word forms). 46% of the body paragraphs have no determined language (headings, numbers, short lines); the page says they are matched by exact word.
- **Line-end hyphens.** The vector and the marked passage are made from the paragraph with every hyphen at the end of a line removed and the lines joined, so `voor-`/`stel` is found as `voorstel`. A true hyphen that happens to stand at a line end (`flexi-`/`job`) is then indexed as `flexijob`; the page says so. The document page keeps showing the text as printed.
- **No unaccent.** It would need the extension and four custom text search configurations in a migration that cannot be exercised on the authoring machine (the PostgreSQL used for the local trial ships no contrib modules). Left out; the page says accents matter. Open for a later item.
- The GIN index is created by a vendor-guarded operation, not declared on the model, so the migration state is the same on both databases and `makemigrations --check` passes on both.
- `django.contrib.postgres` is not added to the installed apps: the field, query, rank and headline classes do not need it.

### 3. One query language, read by the application

The query is parsed in Python into alternatives (separated by OR) of terms (word, quoted phrase, either with a leading minus). The same parsed form drives both back ends: on PostgreSQL each term becomes `phraseto_tsquery(config, term)` combined with `&`, `|` and `!!`; on SQLite each word becomes a LIKE. Passing the raw string to `websearch_to_tsquery` would give the reader the same syntax, but two parsers for one query, and the application needs its own anyway to refuse bad input and to explain what it understood. Refused: empty, no word of two characters or more, only excluded words, longer than 100 characters, more than 12 terms.

### 4. Results

One list, titles first, then paragraphs. PostgreSQL: by the database's rank (`ts_rank`, how often the words occur). The rank is not divided by the length of the paragraph: on the real texts that put headings of one or two words before every sentence. SQLite: no rank; newest dossier first. At most 1,000 results are listed (the page says when more match). The ids of the capped list are read in one query and the page's twenty rows in a second, which also computes the marked passages, so `ts_headline` runs for twenty rows only. Passages are handed to the template as pieces of (text, marked or not) and escaped there; no HTML is built from stored text. A passage longer than 700 characters is shortened around its first marked word.

"Found by software" is said per document: when the dossier's stored versions include one in this document with origin "detected", the result carries the existing warning tag.

Filters for type and status are resolved to a set of dossiers first and applied as `dossier IN (...)`. Values come from the database; an unknown value is refused (400), as on the start page.

### 5. The simple local search

Measured on the local database: one LIKE scan of the block table takes about 1.0 s; the same scan with the line-end hyphens and line breaks replaced in SQL takes 2.8 s. So the SQLite back end searches the text as stored: a word split at a line end is not found, a quoted phrase is read as all of its words in the same paragraph, only ASCII letters match regardless of case. One scan per search, in the order of the block index, stopped after 1,001 matches. The page labels it "simple local search" with these limits. Measured through the page on the local database after the trial (1,171,575 blocks): the five queries of the brief took between 0.2 and 1.2 s (README "Verified"), under the three seconds at which the brief asks for a restriction, so none was added.

### 6. Topics

Read from `Dossier.extra["Eurovoc-hoofddescriptor"]`, exactly as printed (Dutch, capitals). No promoted column: the dossier table has 1,963 rows and the grouped JSON lookup is measured in milliseconds (see README "Verified"). The address of a topic is the printed label, percent-encoded; the address pattern accepts any character, because the label is whatever the Chamber prints, and the label is compared with the stored value exactly. The other printed rows (descriptors, candidate descriptors, free keywords) are shown on the dossier overview as printed and have no pages.

### 7. Not built

A JSON search endpoint (it would need the paging, the limits and the two back ends documented a second time; left for when a reader asks). Search inside amendments, reports and plenary reports (not stored for bulk dossiers). Translation of descriptors.

## Risks

- PostgreSQL timings on the production machine are not known; ranking a very common word reads every matching vector. The cap bounds the result, not the ranking. Measured only on a local PostgreSQL 16.2 on the authoring machine, on a copy of the local database (README): the five queries took 0.04 to 0.16 s, the common word "wet" 0.24 s.
- The full fetch of pending main documents (about 1,600 PDFs) is run by the owner after merge; until then the coverage statement on the search page shows the small share.
