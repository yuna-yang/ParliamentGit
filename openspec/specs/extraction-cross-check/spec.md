# extraction-cross-check Specification

## Purpose
Each extraction step answered again by independent program methods, the answers stored side by side with a verdict, and the disagreements listed for a person. Agreement of methods is evidence, not proof.

## Requirements

### Requirement: Each extraction step is answered by more than one program method
The system SHALL answer each of these questions about stored data by the first way (the one whose answer the site shows) and by at least one other program method written without the first way's functions or rules: where a version of a bill's text starts and ends in its document; whether the stored text of a document is what its PDF holds; whether the number and date read from the dossier page are those the document prints; how many paragraphs are unchanged, reworded, removed and added between two versions; which amendments an amendment sheet holds. It SHALL also test what was read from each dossier page against rules the page must satisfy on its own, and SHALL say that this is one source and no second reading. No language model SHALL take part.

#### Scenario: A government bill whose chapter heading is printed three times
- **WHEN** a main document prints the heading of its first chapter in the memorandum, in the preliminary draft and in the bill, and the bill is the last of the three
- **THEN** the run of numbered articles closed by the dating line, the wording shared with the adopted text and the bookmark of the PDF all place the text in the bill, and their answers are stored beside the first way's

#### Scenario: A method that cannot answer
- **WHEN** a method cannot answer (no article 1, no adopted text to align with, no bookmarks, a file the second reader cannot open)
- **THEN** it gives no answer and the reason is stored; it never guesses

#### Scenario: A document that only points to another
- **WHEN** a document says its text is that of another document
- **THEN** the other methods are not run for it and the row says there is no first and last paragraph to compare

### Requirement: Verdicts are agreement, tolerance, disagreement or not comparable
The system SHALL store for every unit (one dossier or one document under one check) one of four verdicts: all methods that answered give the same answer; they differ by no more than the tolerance stated for the check; they differ by more; or fewer than two methods answered, with the reason. A result within the tolerance SHALL never be counted or worded as agreement. Each tolerance SHALL be stated with the measurement it comes from. The wording everywhere SHALL be that methods agree, never that anything is verified or checked by a person.

#### Scenario: The first way includes a chapter heading
- **WHEN** the first way starts at the heading of the first chapter and the run of articles starts at article 1, four blocks later, and both end at the same paragraph
- **THEN** the verdict is "within the tolerance" of 6 blocks, not agreement

#### Scenario: Articles run on after what the first way takes for an annex
- **WHEN** the first way ends a version at an annex heading and numbered articles follow it
- **THEN** the verdict is disagreement, the summary says which method differs and by how many blocks, and names the one method without which the others agree

#### Scenario: A bookmark on another part of the file
- **WHEN** the PDF's bookmark puts the bill on other pages than those the other methods place the text on
- **THEN** the verdict is disagreement

#### Scenario: Stored text read backwards
- **WHEN** the stored lines of a page hold the same letters as the second reading but do not stand in it as runs
- **THEN** the verdict is disagreement and the lines whose mirror image stands in the second reading are counted as read backwards

### Requirement: Each method says what it shares with the others
Every stored answer SHALL name the method, its version and the input it has in common with other methods (the stored blocks made by one PDF reader, the stored file, the dating line). The page SHALL state for each check what its methods share and therefore cannot check.

#### Scenario: Methods that read the same blocks
- **WHEN** the first way, the run of articles and the shared wording agree on a document
- **THEN** the row and the page say that all three read the same stored blocks, so a block cut wrongly by the PDF reader would mislead all three

### Requirement: The cross-checks are made by an offline, resumable command
The command `cross_check <legislature>` SHALL compute the units of every check, or of the checks and the dossier named, from stored rows and stored copies only, without any request to an official site. A unit whose stored row was made from the same inputs by the same method versions SHALL NOT be computed again; each unit SHALL be stored in a transaction of its own. A run over a whole legislature SHALL remove the rows of units that no longer exist. The command SHALL print, per check, how many units were computed and the stored totals per verdict, and SHALL end with an error when it could not run (no dossier of the legislature, an unknown dossier or check) or when a stored copy it needs cannot be read; a disagreement is a result and no error.

#### Scenario: Second run
- **WHEN** the command is run twice in a row
- **THEN** the second run computes nothing, writes nothing and prints the same totals

#### Scenario: Interrupted run
- **WHEN** a run stopped before all units were stored
- **THEN** the next run computes only the missing units

#### Scenario: Changed input
- **WHEN** a document's filing date changes on the dossier page
- **THEN** only the units that depend on it are computed again

#### Scenario: Missing stored copy
- **WHEN** the stored copy of a PDF cannot be read
- **THEN** nothing is stored for the units that need it, the other units are stored, and the command ends with an error naming the units

#### Scenario: No request
- **WHEN** the command runs
- **THEN** the fetcher is never called

### Requirement: A page lists the checks with disagreements first
The page `/checks/<legislature>/` SHALL show, per check, how many units have each verdict, each count opening its rows, and by default the disagreements of the start-and-end check with the largest difference first. Each row SHALL show the methods' answers side by side with their versions, the reason where a method gave none, and links to the dossier, the document's text on the site, the comparison and the official PDF or dossier page. The page SHALL say what agreement is and is not, what each check's methods share, when the rows were made, and that a text stored since then is not checked until the command runs again. Unknown parameters, checks or verdicts SHALL be refused; an unknown dossier or legislature is "not found".

#### Scenario: Disagreements first
- **WHEN** the page is opened without parameters
- **THEN** it lists the rows of the start-and-end check on which the methods disagree, the largest difference first

#### Scenario: One dossier
- **WHEN** the page is asked for one dossier
- **THEN** it lists every check of that dossier, of every verdict

#### Scenario: Nothing stored
- **WHEN** no cross-check is stored for the legislature
- **THEN** the page says so and names the command
