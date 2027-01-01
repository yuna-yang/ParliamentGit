## MODIFIED Requirements

### Requirement: Paragraph counts per dossier and language
For a dossier with at least two versions of its text, the system SHALL give, for Dutch and for French, how many paragraphs of the earliest version are unchanged, reworded, moved and removed in the latest version, and how many paragraphs were added in the latest version. The counts SHALL be those of the existing comparison of these two versions, and each count SHALL link to that comparison in that language.

#### Scenario: One article reworded
- **WHEN** the earliest version has two paragraphs and the latest changes a date in the second
- **THEN** the Dutch counts are 1 unchanged, 1 reworded, 0 moved, 0 removed, 0 added, and each links to the comparison of those two versions in Dutch

#### Scenario: Fewer than two versions
- **WHEN** a dossier has one version or none
- **THEN** no counts are shown for it

### Requirement: Limits are printed beside the counts
Wherever the counts of a dossier are shown, the page SHALL state what counts as moved, that a printed note of a former number names the partner of a paragraph, that differences only in spaces or capitals are not counted, that a word broken at the end of a printed line is not counted as a change and that a block is divided at a line holding only the number of an article, chapter, title, section or book, and that several paragraphs, a list or a quoted text one printing stores as one block and the other as several, or a paragraph a page break cuts before a capital letter or a number, is still counted as reworded, removed or added, and, for versions found by software, that a version may start or end in the wrong place, that footnotes are compared with the text, that annexes are meant to be left out, and that no editor checked the versions. The overview of a legislature SHALL give the share of such paragraphs as measured, naming the set of comparisons and the date of the measurement.

#### Scenario: Dossier with versions found by software
- **WHEN** a reader opens the overview of such a dossier
- **THEN** these limits and the notice that no editor checked the versions stand beside the counts

### Requirement: The table is filtered, sorted and paged on the server
The table of compared dossiers SHALL be filtered by type of main document and by language, ordered by dossier number or, on request, by the number of changed paragraphs, and paged, all by the server and without a script.

#### Scenario: Filter by type
- **WHEN** a reader chooses the type WETSONTWERP - KAMER
- **THEN** only dossiers whose main document is printed with that type are listed

#### Scenario: Sort by changed paragraphs
- **WHEN** a reader asks for the dossiers with the most changed paragraphs first
- **THEN** the rows are ordered by the sum of reworded (without those only renumbered), moved, removed and added paragraphs, and the counts stay separate columns

#### Scenario: Unknown sort order
- **WHEN** the address names a sort order or language the page does not offer
- **THEN** the request is refused as a bad request

### Requirement: Coverage counts the discussion of the articles
The coverage figures of the overview and of the coverage command SHALL include: dossiers with a passage read from the commentary, from the opinion and from a committee report; committee reports listed for compared dossiers, stored and read, and refused; passages, and of them those listed only; vote sentences; and per language the reworded, moved or removed paragraphs counted by the reading command and how many of them have a passage beside them, summed over the counts made by the running code after the last reading of each dossier; and the comparisons waiting for the reading command. Each SHALL say that it was read by software and checked by no editor. The overview SHALL show these figures only while the discussion is shown (article-discussion); the coverage command SHALL print them always.

#### Scenario: One report listed
- **WHEN** a compared dossier lists one committee report whose text is not stored
- **THEN** the figure of reports listed is 1 and that of reports stored is 0
