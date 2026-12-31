## ADDED Requirements

### Requirement: An annex behind an adopted text is no part of it
The run of articles and the shared wording SHALL read an adopted text only up to its annex. The annex SHALL start at the paragraph that opens a page and from which on the text prints what the main document prints behind the closing line of the bill and not in the bill, for at least a quarter of its words. The answers SHALL name the paragraph the annex starts at.

#### Scenario: Tables behind the articles
- **WHEN** an adopted text prints, from the top of a page, tables that the main document prints behind the King's signature
- **THEN** the run of articles and the shared wording end before that page

#### Scenario: A new last article
- **WHEN** the last article of an adopted text stands nowhere in the main document
- **THEN** it is no annex

### Requirement: An annex without a main document to compare with
Where the main document is not stored or numbers no articles, the annex SHALL start at the first page behind the last article from which on the text stands in one language, for at least 12 paragraphs. A page that opens with the heading of an annex and starts articles numbered from 1 again SHALL open an annex in every case.

#### Scenario: A regulation annexed to a proposal
- **WHEN** a page opens with "BIJLAGE" and holds a new article 1 behind the articles of the text
- **THEN** the text ends before that page

### Requirement: The King closes the bill
Of several closed runs of articles in a document, the bill SHALL be the last one closed by the King's line ("Gegeven te", "Donné à"); where he closes none, the last one that does not stand under the heading of an annex.

#### Scenario: A law that approves a treaty
- **WHEN** a bill of two articles closed by "Gegeven te Brussel" is followed by a treaty closed by "Gedaan te Brussel, 19 oktober 2018"
- **THEN** the run is that of the bill

### Requirement: A file with several numbered bills
Where a file holds several numbered bills behind its cover ("WETSONTWERP (I)", "WETSONTWERP (II)"), the run of articles and the bookmarks SHALL give no answer and say why.

#### Scenario: Two dossiers print one file
- **WHEN** documents 1619/001 and 1620/001 are the same file with bills I and II
- **THEN** each is compared by the shared wording only

### Requirement: The reasons why a text cannot be compared are told apart
A document that points to another text SHALL have the reason `ambiguous-pointer` when it does not name exactly one document, `partial-pointer` when it holds only some articles and prints none, `target-has-no-text` when the document it names has no version. A document of a kind in which the first way knows no heading SHALL have `no-text-heading`. A text without numbered articles that shares its wording with no other document SHALL have `rewritten-resolution`.

#### Scenario: A pointer to a text that was not found
- **WHEN** a document says that its text is that of document 003 and no version is stored for 003
- **THEN** the reason is `target-has-no-text`
