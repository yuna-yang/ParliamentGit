# text-search Specification

## Purpose
Let a reader find passages in the titles of the stored dossiers and in the stored paragraphs of their texts, with the words marked and a link to the paragraph, and say on every page what is searched and what is not.

## Requirements

### Requirement: Search over titles and stored paragraphs
The site SHALL offer a search page that looks for the reader's words in the Dutch titles of all dossiers and in the stored body paragraphs of document texts. Each result SHALL be a passage: for a paragraph, its text with the query words marked, its language as stored (Dutch, French, German or not determined), the dossier, the document, and a link that opens the document's text page at that paragraph's anchor; for a title, the title with the query words marked and a link to the dossier. Page headers and footers SHALL NOT be searched. Results SHALL be listed twenty to a page and at most 1,000 in all, and the page SHALL say so when more match. Titles SHALL come first; where titles and texts are searched together at most ten titles SHALL be listed, and when more titles match the page SHALL say how many and link to the list of all of them, so that a word of many titles does not push the paragraphs out of the list.

#### Scenario: Word in a pending bill
- **WHEN** a reader searches a word that stands in a stored paragraph of a main document
- **THEN** the result shows that paragraph with the word marked, its language, the dossier and document, and links to the paragraph's anchor on the text page

#### Scenario: Word in a title
- **WHEN** the word stands in the title of a dossier without stored text
- **THEN** the dossier is listed as a title result

#### Scenario: Many results
- **WHEN** more than twenty passages match
- **THEN** the page links to the next page and keeps the query and the filters

#### Scenario: Word of many titles
- **WHEN** more titles match than are listed before the paragraphs
- **THEN** the paragraphs follow the first titles, and the page says how many titles match and links to all of them

### Requirement: The page states what is searched
Every search page, with or without results, SHALL state first, with numbers computed from the database, how many dossiers have stored text out of how many are stored, and that documents other than the stored main documents and adopted texts (amendments, reports, opinions of the Council of State published as a document of their own) are not searched. When the text of amendment sheets is stored (by the bulk amendment step, by the scheduled refresh or for a dossier an editor prepared), the statement SHALL say how many of the amendment sheets the dossier pages list are searched, SHALL NOT say that amendments are not searched, and SHALL say how many amendment sheets are not searched as long as there are any. When the text of committee reports is stored (by the bulk report step or for a dossier an editor prepared), the statement SHALL say in the same way how many of the committee reports the dossier pages list are searched and how many are not. When texts of other documents are stored for dossiers an editor prepared, the statement SHALL count them as searched, apart from the amendment sheets and the committee reports, and SHALL except them from what it says is not searched.

#### Scenario: Small coverage
- **WHEN** 2 of 3 stored dossiers have stored text
- **THEN** the page says that the text of 2 of 3 dossiers is searched and that other documents are not

#### Scenario: Report of a dossier an editor prepared
- **WHEN** the text of a committee report of a dossier an editor prepared is stored
- **THEN** the statement counts it among the committee reports searched and not among the other documents

#### Scenario: Another document of a dossier an editor prepared
- **WHEN** the text of an opinion of the Council of State listed as a document of its own is stored
- **THEN** the statement counts one other document as searched and says that other documents are not searched except that one

#### Scenario: Amendment sheets read in part
- **WHEN** the text of 1 of the 2 amendment sheets the dossier pages list is stored
- **THEN** the statement says that 1 of the 2 amendment sheets is searched and names the other 1 among what is not searched

### Requirement: A passage from an amendment sheet is labelled
The stored text of an amendment sheet SHALL be searched like any other stored text, and SHALL be indexed in the transaction that stores it. A passage from a document that the dossier page lists as an amendment sheet SHALL show the document's type as printed and a label saying that it is an amendment sheet, that is wording its authors propose and their justification and not the text of the bill, with a link to the amendments page of the dossier. A passage from any other document SHALL NOT carry that label.

#### Scenario: Word of a justification
- **WHEN** a reader searches a word that stands in the justification of an amendment on a stored sheet
- **THEN** the passage is listed with the printed type of the document and the amendment-sheet label, and its link opens the text page of the sheet at that paragraph

#### Scenario: Word of a bill
- **WHEN** the passage stands in a main document
- **THEN** it carries no amendment-sheet label

### Requirement: Query language
A query SHALL be read as: several words, all of which must occur in the passage; a phrase in double quotes; a word or phrase with a leading minus sign, which must not occur; and OR between groups of words, either of which may match. An empty query SHALL show the form and the explanation and no results. A query without a wanted word that holds at least two letters or digits together (so `a_b` and `a:b:c`, which a database may read as single letters, are too short), with only excluded words, longer than 100 characters or with more than 12 terms SHALL be refused with an explanation and SHALL NOT be run. Everything a reader typed SHALL be escaped wherever it is shown.

#### Scenario: All words
- **WHEN** a reader searches two words
- **THEN** only passages holding both are listed

#### Scenario: Excluded word
- **WHEN** a reader searches a word and a second word with a minus sign
- **THEN** passages holding the second word are not listed

#### Scenario: Either word
- **WHEN** a reader searches `pension OR pensioen`
- **THEN** passages holding either word are listed

#### Scenario: Single letters joined by a sign
- **WHEN** the query is `a_b`
- **THEN** the page answers with a bad-request status and says the query is too short

#### Scenario: Too long
- **WHEN** the query is longer than 100 characters
- **THEN** the page answers with a bad-request status and says the query is too long

#### Scenario: Markup in the query
- **WHEN** the query contains `<script>`
- **THEN** the page shows it as text

### Requirement: Filters
The search SHALL filter by language of the paragraph, by the type printed for the dossier's main document, by the status printed on the dossier page, and by titles only or texts only. Titles are Dutch: with another language chosen no title is listed, and a query with another language and titles only, which leaves nothing to search, SHALL be refused with that explanation and SHALL NOT be answered as if nothing was found. A filter value the site does not know, a parameter it does not take and a parameter given twice SHALL be refused as a bad request.

#### Scenario: French only
- **WHEN** a reader searches a word with the language French
- **THEN** only French paragraphs are listed

#### Scenario: French titles
- **WHEN** a reader searches a word with the language French and titles only
- **THEN** the page answers with a bad-request status and says that titles are stored in Dutch only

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

### Requirement: Words the index does not hold are never dropped silently
A text search configuration does not index its language's very common words (in Dutch "de", "het"; in French "le", "la"). On PostgreSQL the search SHALL establish from the database, before it runs, what each configuration it is about to search would drop: of every term whether anything is left of it, and of every word in it whether it is looked for, a word being what the index reads as one (letters and digits that stand together, so `van_wet` is "van" and "wet", and `l'article` is "l" and "article"). It SHALL then: refuse, with an explanation and without running, a query whose excluded word or phrase holds such a word in a place that is searched, because the exclusion could not be applied there; find nothing in a place for a side of OR of which no wanted word is left there, instead of listing whatever lacks the excluded words; refuse a query of which no wanted word is left in any place searched; and say on the result page which words were left out and in which places (titles, or the paragraphs of a language), and which places were not searched at all. When nothing is found and a place was not searched or a word was left out, the page SHALL NOT say that no title or paragraph holds the words. The explanation of the query language SHALL say where very common words are searched and where they are not.

#### Scenario: Excluded common word
- **WHEN** a reader searches `pensioen -het` in Dutch paragraphs
- **THEN** the query is refused and the page says that "het" is too common to be looked for there

#### Scenario: Excluded term with a common half
- **WHEN** a reader searches `pensioenen -van_wet` in Dutch paragraphs
- **THEN** the query is refused because "van" is too common there, and paragraphs holding "wet" are not left out silently

#### Scenario: Common word with an exclusion
- **WHEN** a reader searches `de -wet` in titles
- **THEN** the query is refused, and no title is listed for lacking "wet"

#### Scenario: Common word searched where it is indexed
- **WHEN** a reader searches `het` in all texts
- **THEN** only paragraphs of other languages or without a determined language are listed, and the page says that Dutch paragraphs were not searched for this query

#### Scenario: Common word among others
- **WHEN** a reader searches `de pensioenen van zelfstandigen`
- **THEN** passages are found by the other words and the page says in which places "de" and "van" were left out

### Requirement: A filter does not take the search off the index
On PostgreSQL a filter on the type of the main document or on the printed status SHALL be applied as a list of the document texts it leaves, established before the index is read, so that the search of a common word with a filter reads the index as it does without one.

#### Scenario: Common word in government bills
- **WHEN** a reader searches a common word with the type of main document chosen
- **THEN** the query that reads the index names document texts and does not join the dossiers

### Requirement: The index is built in batches and kept current
A command `build_search_index` SHALL index the stored document texts that are not in the index, one document per transaction, report its progress, and when run again continue with what is left. With `--rebuild` it SHALL index every text again. Storing a document's text SHALL index it in the same transaction. On a database other than PostgreSQL the command SHALL say that there is no index to build and change nothing.

#### Scenario: Stopped and run again
- **WHEN** the command is stopped after some documents and run again
- **THEN** the documents already indexed are not indexed again and the others are

#### Scenario: Text stored after the build
- **WHEN** a document's text is stored after the index was built
- **THEN** its paragraphs are found without running the command

#### Scenario: Text stored by the scheduled refresh
- **WHEN** the scheduled refresh stores the text of a document
- **THEN** its paragraphs are indexed in the transaction that stores the text, and are found without running the command

### Requirement: The page says when the index is incomplete
On PostgreSQL the search page SHALL say how many stored document texts are not in the index yet when there are any, instead of presenting their absence as "no result".

#### Scenario: Index not built
- **WHEN** texts are stored and none is indexed
- **THEN** the page says that none of the stored texts is in the search index yet and names the command

### Requirement: Simple search on SQLite
On SQLite the search SHALL work on the same tables with case-insensitive matching by LIKE and return results of the same shape, and the page SHALL label it as the simple local search and state its limits: no word forms, a phrase is read as all of its words in the same paragraph, a word split at a line end is not found, no ranking; and that each search reads every stored paragraph, which takes longest the first time.

#### Scenario: Local run
- **WHEN** the site runs on SQLite and a reader searches a word
- **THEN** paragraphs holding those letters are listed and the page says it is the simple local search

### Requirement: A passage from a committee report is labelled
A passage from a document that the dossier page lists as a committee report SHALL show the document's type as printed and a label saying that it is a committee report, what was said and voted in committee and not the text of the bill, with a link to the dossier's Discussion page when the discussion is shown.

#### Scenario: Word of a report
- **WHEN** a reader searches a word that stands in a stored committee report
- **THEN** the passage carries the committee-report label
