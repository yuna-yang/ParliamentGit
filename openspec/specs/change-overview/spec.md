# change-overview Specification

## Purpose
Say how much of a bill's text changed in the Chamber, per dossier and across a legislature, and where the dossiers of a legislature stand, with coverage stated first and every figure leading to the records behind it.

## Requirements

### Requirement: Paragraph counts per dossier and language
For a dossier with at least two versions of its text, the system SHALL give, for Dutch and for French, how many paragraphs of the earliest version are unchanged, reworded, moved and removed in the latest version, and how many paragraphs were added in the latest version. The counts SHALL be those of the existing comparison of these two versions, and each count SHALL link to that comparison in that language.

#### Scenario: One article reworded
- **WHEN** the earliest version has two paragraphs and the latest changes a date in the second
- **THEN** the Dutch counts are 1 unchanged, 1 reworded, 0 moved, 0 removed, 0 added, and each links to the comparison of those two versions in Dutch

#### Scenario: Fewer than two versions
- **WHEN** a dossier has one version or none
- **THEN** no counts are shown for it

### Requirement: Renumbered paragraphs are told apart from reworded ones
Of the reworded paragraphs, the system SHALL also give how many differ from their counterpart only in the article number that opens them, with its note of the former number. These SHALL stay part of the reworded count, SHALL be shown beside it, and SHALL be left out when dossiers are ordered by changed paragraphs. A number inside the text of a paragraph SHALL count as wording.

#### Scenario: Article renumbered after an insertion
- **WHEN** the latest version inserts a new article 2 and prints the former article 2, word for word, as "Art. 3 (vroeger art. 2)"
- **THEN** the counts are 1 added, 1 reworded, and 1 of the reworded differing only in its article number

#### Scenario: Reference inside the text
- **WHEN** "In artikel 3" becomes "In artikel 4" inside a paragraph
- **THEN** the paragraph is reworded and not counted as only renumbered

### Requirement: An opening reference to an article is wording
A paragraph that opens with "Artikel N", "Article N" or "Art. N" followed by a lower-case word SHALL be read as a sentence about that article, not as the heading of an article: a change of that number SHALL count as a change of wording.

#### Scenario: Paragraph that opens with a reference
- **WHEN** "Artikel 12 van dezelfde wet wordt opgeheven." becomes "Artikel 13 van dezelfde wet wordt opgeheven."
- **THEN** the paragraph is reworded and not counted as only renumbered

#### Scenario: Heading run into its article
- **WHEN** "Art. 3 De wet treedt in werking." becomes "Art. 4 (vroeger art. 3) De wet treedt in werking."
- **THEN** the paragraph is counted as only renumbered

### Requirement: A comparison that does not start from the main document says so
When the earliest version of a dossier is not taken from its main document, the dossier's counts and its row in the overview SHALL say that the counts do not start from the text as introduced, and the coverage figures SHALL give how many comparisons start from the main document.

#### Scenario: No version located in the main document
- **WHEN** the earliest version stored is the text adopted by the committee in document 004
- **THEN** the block says the earliest version is not from the main document and the overview row names document 004

### Requirement: Same text by statement is a true zero
When the latest version only states that its text is the same as the earliest, the system SHALL show zero reworded, zero removed and zero added with the number of paragraphs, and SHALL say that the document itself states this. It SHALL NOT present the dossier as not counted.

#### Scenario: Plenary text identical to the bill
- **WHEN** the adopted text says it is the same as document 001 and document 001 holds the earliest version
- **THEN** the dossier shows zeros and the words that the text is the same by the document's own statement

### Requirement: A version that runs on into an annex is not counted
When a version found by software, which the finder ends at the annex headings it recognises, still holds a paragraph that opens with the word "Bijlage", "Bijlagen", "Annexe" or "Annexes", is not a sentence and is followed by no further article, the system SHALL store no counts for that dossier and language and SHALL store the reason in their place, naming the version and the heading. The dossier's pages SHALL give that reason instead of counts, and the comparison SHALL stay available.

#### Scenario: Annex under a heading the finder recognises
- **WHEN** an adopted text prints a block "Bijlage" and a list after its last article
- **THEN** the version ends with the last article and the dossier is counted as it would be without the annex

#### Scenario: Adopted text followed by an annex under another heading
- **WHEN** the adopted text of a dossier prints "Bijlage Europees reparatie-informatieformulier" and a list after its last article, a heading at which the finder does not end the version
- **THEN** no counts are stored for the dossier, its page says the latest version runs on into an annex and names the heading, and the command reports the dossier with that reason

#### Scenario: Annex before the date that closes a members' bill
- **WHEN** the text of a members' bill prints "Bijlagen" and a table between its last article and its date
- **THEN** no counts are stored for the dossier and its page says the earliest version runs on into an annex

### Requirement: What is not taken for an annex
The system SHALL NOT withhold the counts of a dossier because of a heading "Bijlage" or "Annexe" that is followed by a further article (an annex the bill itself inserts), because of a sentence that begins with that word, in a version declared by an editor, or when the latest version is the same text by statement.

#### Scenario: Annex inserted by an article
- **WHEN** an article inserts an annex whose heading "Bijlage A", at which the finder does not end the version, is followed by a further article
- **THEN** the dossier is counted

#### Scenario: Version declared by an editor
- **WHEN** the versions of a dossier were declared by an editor
- **THEN** the dossier is counted whatever its last paragraphs say

#### Scenario: Same text by statement
- **WHEN** the latest version only states that it is the same text as the earliest, and that text runs on into an annex
- **THEN** the dossier shows the true zero and is not presented as not counted

### Requirement: Limits are printed beside the counts
Wherever the counts of a dossier are shown, the page SHALL state what counts as moved, that a printed note of a former number names the partner of a paragraph, that differences only in spaces or capitals are not counted, that a word broken at the end of a printed line is not counted as a change and that a block is divided at a line holding only the number of an article, chapter, title, section or book, and that several paragraphs, a list or a quoted text one printing stores as one block and the other as several, or a paragraph a page break cuts before a capital letter or a number, is still counted as reworded, removed or added, and, for versions found by software, that a version may start or end in the wrong place, that footnotes are compared with the text, that annexes are meant to be left out, and that no editor checked the versions. The overview of a legislature SHALL give the share of such paragraphs as measured, naming the set of comparisons and the date of the measurement.

#### Scenario: Dossier with versions found by software
- **WHEN** a reader opens the overview of such a dossier
- **THEN** these limits and the notice that no editor checked the versions stand beside the counts

### Requirement: Leaving annexes out is stated as an aim, not as a fact
For versions found by software, the pages that show counts SHALL say that a version ends where the software recognises the heading of an annex, that a version still found to run on into an annex is not counted and that an annex the software does not recognise is counted as text. No page SHALL state as a fact that annexes are left out.

#### Scenario: Page of a counted dossier
- **WHEN** a reader opens a dossier whose versions were found by software
- **THEN** the page says annexes are meant to be left out, where a version ends, and what happens when a version runs on into an annex all the same

### Requirement: The wording names no actor
Pages and commands SHALL describe the counts as text changed in the Chamber. They SHALL NOT say that members, parliament or the government changed the text, SHALL NOT give a percentage or a score, and SHALL NOT rank people or parties. Ordering the table of compared dossiers by changed paragraphs at a reader's request is an order of rows whose counts stay separate, not a score.

#### Scenario: Government bill amended in committee
- **WHEN** the counts of a government bill are shown
- **THEN** the page says the text changed in the Chamber and does not say by whom

### Requirement: Counts are stored by a command
A command taking a legislature SHALL store the counts of every dossier of that legislature that has at least two versions, without any request to a site, one dossier per transaction, and SHALL report how many rows it wrote, how many were already current and how many could not be counted and why. Running it again without a change SHALL write nothing.

#### Scenario: Second run
- **WHEN** the command is run twice in a row
- **THEN** the second run reports no row written

#### Scenario: No text in a language
- **WHEN** the two versions have no French text in common
- **THEN** the reason is stored for French, the command reports it, and the dossier's page gives that reason instead of counts

### Requirement: The count command refuses a legislature of which nothing is stored
For a legislature of which no dossier is stored, the command that stores the counts SHALL stop with an error that says so and SHALL write nothing, so that a mistyped number does not look like a finished count.

#### Scenario: Legislature of which nothing is stored
- **WHEN** the command is given a legislature without any stored dossier
- **THEN** it stops with an error and leaves no log file

### Requirement: Outdated counts are never shown
A stored count SHALL be shown only when it was made for the dossier's current first and last version and by the current versions of the comparison, the finder and the counting code. Otherwise the page SHALL say that the paragraphs have not been counted yet, and the command SHALL count them again.

#### Scenario: Versions found again
- **WHEN** the versions of a dossier are stored again after its counts were made
- **THEN** its page says the paragraphs have not been counted yet until the command runs again

#### Scenario: Code version changed
- **WHEN** the version of the comparison code differs from the one a row was made with
- **THEN** the row is not shown and the next run of the command replaces it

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

### Requirement: Coverage from the command line
A command taking a legislature SHALL print the same coverage figures as the overview page.

#### Scenario: Same figures
- **WHEN** the command is run for a legislature
- **THEN** each figure it prints equals the figure on that legislature's overview page

### Requirement: Table of compared dossiers
The overview SHALL list every dossier with stored counts: its code and title, the type of its main document as printed, the committees its procedure calendar prints, the number of amendment documents its page lists, the two versions compared and the counts as links to the comparison. A row found by software SHALL carry the notice that no editor checked it.

#### Scenario: Government bill
- **WHEN** the main document of a compared dossier is printed WETSONTWERP - KAMER
- **THEN** its row shows that label with "government bill" beside it, and a WETSVOORSTEL shows "member bill"

#### Scenario: Row found by software
- **WHEN** the versions of a listed dossier were found by software
- **THEN** its row says they were found by software and not checked by an editor

### Requirement: Dossiers that were not counted are named under the table
Compared dossiers whose paragraphs were not counted in the chosen language SHALL have no row in the table and SHALL be named under it, each with the stored reason and a link to its comparison.

#### Scenario: Dossier not counted
- **WHEN** a compared dossier has a stored reason instead of counts
- **THEN** it is named under the table with that reason and a link to its comparison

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

### Requirement: Where bills stop
The overview SHALL count the dossiers of the legislature by the status the Chamber prints, exactly as printed, with combined labels kept together and "no status printed" for dossiers whose page prints none, split by the type of the main document. It SHALL NOT infer a status and SHALL say that a pending dossier has not failed.

#### Scenario: Page without a status
- **WHEN** a dossier's page prints no status
- **THEN** it is counted under "no status printed"

#### Scenario: Combined labels
- **WHEN** a page prints AANGENOMEN KAMER and BEEINDIGD SENAAT
- **THEN** the dossier is counted under both labels together, not under AANGENOMEN KAMER alone

### Requirement: Milestone dates and the time to the Chamber vote
For each status and type the overview SHALL give how many dossiers have a submission date, a Chamber vote date, a law date and a Gazette publication date, and the median number of days from submission to Chamber vote of those that have both, with their number. Dossiers whose vote is dated before the printed submission date SHALL be named.

#### Scenario: Median
- **WHEN** three dossiers of a group have both dates, 10, 20 and 60 days apart
- **THEN** the group shows a median of 20 days over 3 dossiers

### Requirement: Every count of where bills stop opens its dossiers
Each count in the "where bills stop" table SHALL link to the list of the dossiers counted.

#### Scenario: Rejected member bills
- **WHEN** a reader follows the count of dossiers printed VERWORPEN KAMER whose main document is a WETSVOORSTEL - KAMER
- **THEN** the start page lists exactly those dossiers

### Requirement: A reproducible sample for a human reading
A command SHALL draw a sample of comparisons found by software (30 unless another size is given) that is the same on every run with the same seed and is spread over the types of main document in proportion to their number, and SHALL write a checklist naming each dossier, the address of its comparison and its counts. It SHALL refuse to overwrite an existing file.

#### Scenario: Same seed
- **WHEN** the command is run twice with the same seed on the same data
- **THEN** both checklists name the same dossiers

#### Scenario: File exists
- **WHEN** the output file already exists
- **THEN** the command stops with an error and leaves the file as it is

### Requirement: The sample command says why nothing can be drawn
When no comparison can be drawn, the sample command SHALL stop and say which applies: no dossier of the legislature is stored, none of its comparisons was found by software, or the counts of those found by software are missing. It SHALL point to the count command only in the last case.

#### Scenario: Only comparisons declared by an editor
- **WHEN** every comparison of the legislature was declared by an editor
- **THEN** the command says that no comparison was found by software and does not tell the operator to count again

### Requirement: The overview of a legislature leads to its cross-checks
The overview of a legislature SHALL link, under its coverage figures, to the page of cross-checks of that legislature.

#### Scenario: Link to the checks
- **WHEN** the overview of legislature 56 is opened
- **THEN** it links to `/checks/56/`

### Requirement: What the line ends set aside is stored and shown with the counts
The stored counts of a dossier SHALL hold, per language, how many words broken at a stored line end the comparison did not take for a change and in how many places it divided a stored block at a heading printed inside it, in both versions together. A paragraph whose only difference from its counterpart is such a word SHALL be counted as unchanged, and a paragraph that differs only in the article number that opens it and in such a word SHALL be counted among the reworded as differing only in its article number. Both figures SHALL be stated per language beside the counts on the dossier's page, above its comparison and in the dossier's JSON; the table of all compared dossiers in the overview of a legislature gives the four counts per dossier without them, and the overview SHALL state both figures as totals for the legislature. The figures SHALL be those of the comparison the counts link to.

#### Scenario: Word broken at a line end
- **WHEN** the latest version breaks one word of an otherwise unchanged paragraph at a line end, and nothing else differs
- **THEN** that paragraph is counted as unchanged, the stored counts hold 1 word set aside for that language, and the dossier's page says so beside the counts

#### Scenario: Heading stored in one block with its article
- **WHEN** the earliest version stores a chapter heading and its first article as one block and the latest stores them apart, with the same wording
- **THEN** no paragraph is counted as reworded, removed or added for that reason, and the stored counts hold the number of places where the block was divided

#### Scenario: Nothing read from the line ends
- **WHEN** neither applies to a dossier
- **THEN** both figures are 0 and are stated as 0

#### Scenario: Overview of a legislature
- **WHEN** a reader opens the overview of a legislature
- **THEN** the coverage list states how many words were set aside and in how many places a block was divided, for all its counted comparisons together

### Requirement: Coverage counts the plenary votes
The coverage figures of a legislature, on the overview page and from the `coverage` command, SHALL also give, computed from the database: the plenary sittings listed, the sittings whose report was read for votes, the reports refused, the votes read by software and not checked by an editor, how many of those are electronic counts, the votes found and not read, the ballots, the questions put to those votes, the questions that print the number of exactly one stored dossier, of more than one, of none that is stored and no number at all, the dossiers for which a vote prints their number, and the roll calls of case files. The overview SHALL link to the list of sittings.

#### Scenario: Same figures
- **WHEN** two sittings were read with five votes read and one not read
- **THEN** the overview and the command print the same figures: 5 read, 1 not read, and the split of the questions by printed number

#### Scenario: A printed number of a dossier that is not stored
- **WHEN** a question prints only the number of a dossier that is not stored
- **THEN** it is counted under "not that of a stored dossier" and under no dossier

### Requirement: Coverage counts the discussion of the articles
The coverage figures of the overview and of the coverage command SHALL include: dossiers with a passage read from the commentary, from the opinion and from a committee report; committee reports listed for compared dossiers, stored and read, and refused; passages, and of them those listed only; vote sentences; and per language the reworded, moved or removed paragraphs counted by the reading command and how many of them have a passage beside them, summed over the counts made by the running code after the last reading of each dossier; and the comparisons waiting for the reading command. Each SHALL say that it was read by software and checked by no editor. The overview SHALL show these figures only while the discussion is shown (article-discussion); the coverage command SHALL print them always.

#### Scenario: One report listed
- **WHEN** a compared dossier lists one committee report whose text is not stored
- **THEN** the figure of reports listed is 1 and that of reports stored is 0

### Requirement: A version that was not wholly read is not counted
When a compared version holds, in the compared language or in none and outside the page margins, a not-text block, the counts of changed paragraphs SHALL NOT be stored for it; the reason SHALL say which version could not be wholly read. Versions that are the same text by statement stay a true zero.

#### Scenario: An unread passage in one version
- **WHEN** the latest version holds a passage that could not be read
- **THEN** the dossier's counts are "not counted" with that reason

### Requirement: A text that is not stored is not called a text without a version
Where a comparison starts from a later document, the dossier page SHALL say whether the text of the main document is stored and holds no version, or is not stored. The coverage SHALL count the comparisons whose main document has no stored text, the documents listed, those without a stored text, and those of them larger than the site reads.

#### Scenario: The main document is too large
- **WHEN** a dossier is compared from a later document and no text of its main document is stored
- **THEN** its page says that the text of the main document is not stored here, not that no version was located in it
