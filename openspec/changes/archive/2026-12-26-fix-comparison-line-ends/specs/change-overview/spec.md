# Spec Delta

## ADDED Requirements

### Requirement: What the line ends set aside is stored and shown with the counts
The stored counts of a dossier SHALL hold, per language, how many words broken at a stored line end the comparison did not take for a change and in how many places it divided a stored block at a heading printed inside it, in both versions together. A paragraph whose only difference from its counterpart is such a word SHALL be counted as unchanged, and a paragraph that differs only in the article number that opens it and in such a word SHALL be counted among the reworded as differing only in its article number. Wherever the counts of a dossier are shown, both figures SHALL be stated per language beside them. The figures SHALL be those of the comparison the counts link to.

#### Scenario: Word broken at a line end
- **WHEN** the latest version breaks one word of an otherwise unchanged paragraph at a line end, and nothing else differs
- **THEN** that paragraph is counted as unchanged, the stored counts hold 1 word set aside for that language, and the dossier's page says so beside the counts

#### Scenario: Heading stored in one block with its article
- **WHEN** the earliest version stores a chapter heading and its first article as one block and the latest stores them apart, with the same wording
- **THEN** no paragraph is counted as reworded, removed or added for that reason, and the stored counts hold the number of places where the block was divided

#### Scenario: Nothing read from the line ends
- **WHEN** neither applies to a dossier
- **THEN** both figures are 0 and are stated as 0

## MODIFIED Requirements

### Requirement: Limits are printed beside the counts
Wherever the counts of a dossier are shown, the page SHALL state that a moved paragraph counts as one removed and one added, that a word broken at the end of a printed line is not counted as a change and that a block is divided at a line holding only the number of an article, chapter, title, section or book, and that several paragraphs, a list or a quoted text one printing stores as one block and the other as several, or a paragraph a page break cuts before a capital letter or a number, is still counted as reworded, removed or added, and, for versions found by software, that a version may start or end in the wrong place, that footnotes are compared with the text, that annexes are meant to be left out, and that no editor checked the versions. The overview of a legislature SHALL give the share of such paragraphs as measured, naming the set of comparisons and the date of the measurement.

#### Scenario: Dossier with versions found by software
- **WHEN** a reader opens the overview of such a dossier
- **THEN** these limits and the notice that no editor checked the versions stand beside the counts

### Requirement: Overview of a legislature opens with coverage
The system SHALL serve one overview page per legislature that holds dossiers, linked from the start page, opening with figures computed from the database: dossiers stored, dossiers that list an adopted text, dossiers with a comparison, comparisons found by software and not checked by an editor, comparisons with stored counts, words broken at the end of a printed line that the stored counts do not take for a change, places where a stored block was divided at a heading before counting (both for Dutch and French together), amendment sheets listed, amendment sheets read, amendments read, how many of those were read by software and not checked by an editor, amendments found and not read, and dossiers that have both a comparison and at least one amendment read. It SHALL state prominently that no editor has checked the comparisons found by software. The note on the table's count of amendment documents SHALL say that it counts documents and where the amendments read from them are counted, and SHALL NOT say that they were not read.

#### Scenario: Legislature with dossiers
- **WHEN** a reader opens the overview of legislature 56
- **THEN** the coverage figures and the notice come before any table

#### Scenario: Legislature without dossiers
- **WHEN** a reader opens the overview of a legislature of which nothing is stored
- **THEN** the answer is "not found"

#### Scenario: Comparison and amendments together
- **WHEN** one dossier has a comparison and two amendments read, and another has a comparison and only an amendment that was not read
- **THEN** the figure for dossiers with both a comparison and an amendment read is 1

#### Scenario: Line ends in the coverage
- **WHEN** the stored counts of two dossiers hold 1 and 2 words set aside at a line end
- **THEN** the coverage figure for such words is 3, on the page and from the command line
