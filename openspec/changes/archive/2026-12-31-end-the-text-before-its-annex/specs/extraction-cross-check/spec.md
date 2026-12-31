## ADDED Requirements

### Requirement: An annex behind an adopted text is no part of it
The run of articles and the shared wording SHALL read an adopted text only up to its annex, and their answers SHALL name the paragraph the annex starts at. An annex SHALL open a page, not in the middle of a sentence, and stand behind the last article of the text's own numbering.

#### Scenario: A new last article that resembles the annex
- **WHEN** a new article 4 opens a page with a sentence that a treaty behind the bill prints almost alike
- **THEN** it is the text's last article and no annex

### Requirement: How an annex is recognised
An annex SHALL start at the first page that opens with the heading of an annex, or from which on the text prints what the main document prints behind the closing line of the bill and not in the bill, for at least a quarter of its words. Where the main document is not stored only the heading SHALL count.

#### Scenario: Tables behind the articles
- **WHEN** an adopted text prints, from the top of a page, tables that the main document prints behind the King's signature
- **THEN** the run of articles and the shared wording end before that page

#### Scenario: A regulation annexed to a proposal
- **WHEN** a page opens with "BIJLAGE" behind the last article and holds a new article 1
- **THEN** the text ends before that page

#### Scenario: A replaced annex inside an article
- **WHEN** a page opens with "Bijlage 1 bij dezelfde wet wordt vervangen als volgt:"
- **THEN** it opens no annex

### Requirement: The King closes the bill
Of several closed runs of articles in a document, those under the heading of an annex SHALL be left out, and the bill SHALL be the last one closed by the King's line ("Gegeven te", "Donné à"), alone or run into the last article; where he closes none, the last closed one.

#### Scenario: A law that approves a treaty
- **WHEN** a bill of two articles closed by "Gegeven te Brussel" is followed by a treaty closed by "Gedaan te Brussel, 19 oktober 2018"
- **THEN** the run is that of the bill

### Requirement: A file with several numbered bills
Where a file holds several numbered bills behind its cover ("WETSONTWERP (I)", "WETSONTWERP (II)"), the run of articles and the bookmarks SHALL give no answer and say why.

#### Scenario: Two dossiers print one file
- **WHEN** documents 1619/001 and 1620/001 are the same file with bills I and II
- **THEN** each is compared by the shared wording only

### Requirement: The reasons why a text cannot be compared are told apart
A document that points to another text SHALL have the reason `ambiguous-pointer` when it does not name exactly one document, `partial-pointer` when it holds only some articles and prints none, `target-has-no-text` when no version is stored of the document it names. A document of a kind in which the first way knows no heading SHALL have `no-text-heading`. A text without any numbered article that shares its wording with no other document SHALL have `rewritten-resolution`.

#### Scenario: A pointer to a text that was not found
- **WHEN** a document says that its text is that of document 003 and no version is stored for 003
- **THEN** the reason is `target-has-no-text`
