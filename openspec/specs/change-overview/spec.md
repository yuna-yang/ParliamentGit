# change-overview Specification

## Purpose
Say how much of a bill's text changed in the Chamber, per dossier and across a legislature, and where the dossiers of a legislature stand, with coverage stated first and every figure leading to the records behind it.

## Requirements

### Requirement: Paragraph counts per dossier and language
For a dossier with at least two versions of its text, the system SHALL give, for Dutch and for French, how many paragraphs of the earliest version are unchanged, reworded and removed in the latest version, and how many paragraphs were added in the latest version. The counts SHALL be those of the existing comparison of these two versions, and each count SHALL link to that comparison in that language.

#### Scenario: One article reworded
- **WHEN** the earliest version has two paragraphs and the latest changes a date in the second
- **THEN** the Dutch counts are 1 unchanged, 1 reworded, 0 removed, 0 added, and each links to the comparison of those two versions in Dutch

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

### Requirement: Limits are printed beside the counts
Wherever the counts of a dossier are shown, the page SHALL state that a moved paragraph counts as one removed and one added and that text one printing runs together and the other sets apart is counted as reworded or added, and, for versions found by software, that a version may start or end in the wrong place, that footnotes are compared with the text, that annexes are left out, and that no editor checked the versions.

#### Scenario: Dossier with versions found by software
- **WHEN** a reader opens the overview of such a dossier
- **THEN** these limits and the notice that no editor checked the versions stand beside the counts

### Requirement: The wording names no actor
Pages and commands SHALL describe the counts as text changed in the Chamber. They SHALL NOT say that members, parliament or the government changed the text, and SHALL NOT give a percentage, a score or a ranking of dossiers, people or parties.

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

### Requirement: Outdated counts are never shown
A stored count SHALL be shown only when it was made for the dossier's current first and last version and by the current versions of the comparison, the finder and the counting code. Otherwise the page SHALL say that the paragraphs have not been counted yet, and the command SHALL count them again.

#### Scenario: Versions found again
- **WHEN** the versions of a dossier are stored again after its counts were made
- **THEN** its page says the paragraphs have not been counted yet until the command runs again

#### Scenario: Code version changed
- **WHEN** the version of the comparison code differs from the one a row was made with
- **THEN** the row is not shown and the next run of the command replaces it

### Requirement: Overview of a legislature opens with coverage
The system SHALL serve one overview page per legislature that holds dossiers, linked from the start page, opening with figures computed from the database: dossiers stored, dossiers that list an adopted text, dossiers with a comparison, comparisons found by software and not checked by an editor, and comparisons with stored counts. It SHALL state prominently that no editor has checked the comparisons found by software.

#### Scenario: Legislature with dossiers
- **WHEN** a reader opens the overview of legislature 56
- **THEN** the coverage figures and the notice come before any table

#### Scenario: Legislature without dossiers
- **WHEN** a reader opens the overview of a legislature of which nothing is stored
- **THEN** the answer is "not found"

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

### Requirement: The table is filtered, sorted and paged on the server
The table of compared dossiers SHALL be filtered by type of main document and by language, ordered by dossier number or, on request, by the number of changed paragraphs, and paged, all by the server and without a script.

#### Scenario: Filter by type
- **WHEN** a reader chooses the type WETSONTWERP - KAMER
- **THEN** only dossiers whose main document is printed with that type are listed

#### Scenario: Sort by changed paragraphs
- **WHEN** a reader asks for the dossiers with the most changed paragraphs first
- **THEN** the rows are ordered by the sum of reworded (without those only renumbered), removed and added paragraphs, and the counts stay separate columns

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
