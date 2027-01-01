## ADDED Requirements

### Requirement: The reason for a missing version is read from the finder's code
In the check of version starts and ends, a document in which the first way finds no version SHALL have the finder's refusal code as its reason class, and never a class derived from the words of the sentence. Every refusal code SHALL be a reason class of the check.

#### Scenario: The sentence changes
- **WHEN** the finder's sentence for a refusal is worded otherwise and its code stays
- **THEN** the reason class of the row stays

## MODIFIED Requirements

### Requirement: How an annex is recognised
An annex SHALL start at the first page that opens with the heading of an annex, or from which on the text prints what the main document prints behind the closing line of the bill and not in the bill, for at least a quarter of its words. Where the main document is not stored that wording SHALL not count. Behind the last article, 1,000 words or more of which at least 16% are figures SHALL be tables, and the annex SHALL start at the first page they open.

#### Scenario: Tables behind the articles
- **WHEN** an adopted text prints, from the top of a page, tables that the main document prints behind the King's signature
- **THEN** the run of articles and the shared wording end before that page

#### Scenario: A regulation annexed to a proposal
- **WHEN** a page opens with "BIJLAGE" behind the last article and holds a new article 1
- **THEN** the text ends before that page

#### Scenario: A replaced annex inside an article
- **WHEN** a page opens with "Bijlage 1 bij dezelfde wet wordt vervangen als volgt:"
- **THEN** it opens no annex

#### Scenario: Tables of a budget whose bill cannot be read
- **WHEN** an adopted budget prints pages of amounts behind its last article under a title that no rule knows
- **THEN** the text ends before the first of those pages

### Requirement: The King closes the bill
Of several closed runs of articles in a document, those under the heading of an annex SHALL be left out, and the bill SHALL be the last one closed by the King's line ("Gegeven te", "Donné à"), alone or run into the last article; where he closes none, the last closed one before an explanatory text that opens behind a closed run.

#### Scenario: A law that approves a treaty
- **WHEN** a bill of two articles closed by "Gegeven te Brussel" is followed by a treaty closed by "Gedaan te Brussel, 19 oktober 2018"
- **THEN** the run is that of the bill

#### Scenario: A regulation annexed with its own explanatory text
- **WHEN** a signed proposal is followed by "TOELICHTING", a new regulation with articles from 1 on, and signatures
- **THEN** the run is the articles of the first proposal
