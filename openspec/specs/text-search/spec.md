# text-search Specification

## Purpose
Let a reader find passages in the titles of the stored dossiers and in the stored paragraphs of their texts, with the words marked and a link to the paragraph, and say on every page what is searched and what is not.

## Requirements

### Requirement: Search over titles and stored paragraphs
The site SHALL offer a search page that looks for the reader's words in the Dutch titles of all dossiers and in the stored body paragraphs of document texts. Each result SHALL be a passage: for a paragraph, its text with the query words marked, its language as stored (Dutch, French, German or not determined), the dossier, the document, and a link that opens the document's text page at that paragraph's anchor; for a title, the title with the query words marked and a link to the dossier. Page headers and footers SHALL NOT be searched. Results SHALL be listed twenty to a page and at most 1,000 in all, and the page SHALL say so when more match.

#### Scenario: Word in a pending bill
- **WHEN** a reader searches a word that stands in a stored paragraph of a main document
- **THEN** the result shows that paragraph with the word marked, its language, the dossier and document, and links to the paragraph's anchor on the text page

#### Scenario: Word in a title
- **WHEN** the word stands in the title of a dossier without stored text
- **THEN** the dossier is listed as a title result

#### Scenario: Many results
- **WHEN** more than twenty passages match
- **THEN** the page links to the next page and keeps the query and the filters

### Requirement: The page states what is searched
Every search page, with or without results, SHALL state first, with numbers computed from the database, how many dossiers have stored text out of how many are stored, and that documents other than the stored main documents and adopted texts (amendments, reports, opinions) are not searched.

#### Scenario: Small coverage
- **WHEN** 2 of 3 stored dossiers have stored text
- **THEN** the page says that the text of 2 of 3 dossiers is searched and that other documents are not

### Requirement: Query language
A query SHALL be read as: several words, all of which must occur in the passage; a phrase in double quotes; a word or phrase with a leading minus sign, which must not occur; and OR between groups of words, either of which may match. An empty query SHALL show the form and the explanation and no results. A query without a word of at least two characters, with only excluded words, longer than 100 characters or with more than 12 terms SHALL be refused with an explanation and SHALL NOT be run. Everything a reader typed SHALL be escaped wherever it is shown.

#### Scenario: All words
- **WHEN** a reader searches two words
- **THEN** only passages holding both are listed

#### Scenario: Excluded word
- **WHEN** a reader searches a word and a second word with a minus sign
- **THEN** passages holding the second word are not listed

#### Scenario: Either word
- **WHEN** a reader searches `pension OR pensioen`
- **THEN** passages holding either word are listed

#### Scenario: Too long
- **WHEN** the query is longer than 100 characters
- **THEN** the page answers with a bad-request status and says the query is too long

#### Scenario: Markup in the query
- **WHEN** the query contains `<script>`
- **THEN** the page shows it as text

### Requirement: Filters
The search SHALL filter by language of the paragraph, by the type printed for the dossier's main document, by the status printed on the dossier page, and by titles only or texts only. Titles are Dutch: with another language chosen no title is listed. A filter value the site does not know, a parameter it does not take and a parameter given twice SHALL be refused as a bad request.

#### Scenario: French only
- **WHEN** a reader searches a word with the language French
- **THEN** only French paragraphs are listed

#### Scenario: Unknown type
- **WHEN** the address names a type of main document that no stored dossier prints
- **THEN** the request is refused as a bad request

### Requirement: A version found by software is marked
A paragraph result SHALL say so, with the site's standing warning, when the document holds a version of the text that software located and no editor checked.

#### Scenario: Detected version
- **WHEN** a result lies in a document in which software found a version of the text
- **THEN** the result carries the tag "found by software, not checked by an editor"

### Requirement: Search on PostgreSQL uses a language-aware index
On PostgreSQL the search SHALL use one index row per body paragraph holding a text search vector built in the configuration of the paragraph's stored language (dutch, french, german; simple when the language is not determined), with a GIN index. Words SHALL match in their word forms according to that configuration. A word split at the end of a printed line SHALL be found as one word. Results SHALL be ordered by rank and the marked passage SHALL come from the database's own headline function. The index table SHALL be created empty by the migration; no migration SHALL rewrite or fill a column of the block table.

#### Scenario: Word form
- **WHEN** a Dutch paragraph holds "pensioenen" and the reader searches "pensioen"
- **THEN** the paragraph is listed with "pensioenen" marked

#### Scenario: Language not determined
- **WHEN** a paragraph without a determined language holds "pensioenen" and the reader searches "pensioen"
- **THEN** that paragraph is not listed, and it is listed for "pensioenen"

#### Scenario: Word split at a line end
- **WHEN** a paragraph prints "voor-" at the end of a line and "stel" at the start of the next
- **THEN** a search for "voorstel" lists it

### Requirement: The index is built in batches and kept current
A command `build_search_index` SHALL index the stored document texts that are not in the index, one document per transaction, report its progress, and when run again continue with what is left. With `--rebuild` it SHALL index every text again. Storing a document's text SHALL index it in the same transaction. On a database other than PostgreSQL the command SHALL say that there is no index to build and change nothing.

#### Scenario: Stopped and run again
- **WHEN** the command is stopped after some documents and run again
- **THEN** the documents already indexed are not indexed again and the others are

#### Scenario: Text stored after the build
- **WHEN** a document's text is stored after the index was built
- **THEN** its paragraphs are found without running the command

### Requirement: The page says when the index is incomplete
On PostgreSQL the search page SHALL say how many stored document texts are not in the index yet when there are any, instead of presenting their absence as "no result".

#### Scenario: Index not built
- **WHEN** texts are stored and none is indexed
- **THEN** the page says that none of the stored texts is in the search index yet and names the command

### Requirement: Simple search on SQLite
On SQLite the search SHALL work on the same tables with case-insensitive matching by LIKE and return results of the same shape, and the page SHALL label it as the simple local search and state its limits: no word forms, a phrase is read as all of its words in the same paragraph, a word split at a line end is not found, no ranking.

#### Scenario: Local run
- **WHEN** the site runs on SQLite and a reader searches a word
- **THEN** paragraphs holding those letters are listed and the page says it is the simple local search
