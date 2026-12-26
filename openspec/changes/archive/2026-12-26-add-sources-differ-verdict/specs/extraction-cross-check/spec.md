## MODIFIED Requirements

### Requirement: Verdicts are agreement, tolerance, disagreement or not comparable
The system SHALL store for every unit (one dossier or one document under one check) of a check with more than one method one of five verdicts: all methods that answered give the same answer; they differ by no more than the tolerance stated for the check; they differ by more; the sources differ; or fewer than two methods answered, with the reason. A result within the tolerance SHALL never be counted or worded as agreement. Each tolerance SHALL be stated with the measurement it comes from. The wording everywhere SHALL be that methods agree, never that anything is verified or checked by a person.

The verdict "the sources differ" (`conflict`) SHALL be stored only when the Chamber's own documents print two different values and the methods read each of them right: each value comes from a different printed source (dossier page and cover; body and annex; Dutch and French column; dossier page and sheet; sheet and register), within each source the methods reading it agree or a second reading of that source confirms the value, and `detail.printed` lists each value with its source, its place (page and block, or line) and the readings that give it. An outcome that names this verdict without at least two such values from different sources SHALL be refused and nothing stored for its unit. It SHALL never be counted or worded as agreement or as disagreement, and nothing SHALL be corrected by it.

A row that is not comparable SHALL carry `detail.reason_class`, a fixed key from the list its check states, and a plain sentence in its summary. The key SHALL be taken from the branch of the code that could not compare, never from the words of a message. An outcome that is not comparable without a reason class, an outcome of another verdict with one, and a reason class the check does not list SHALL be refused and nothing stored for its unit.

For where a version starts and ends, the tolerance SHALL apply to the first paragraph only (6 blocks: the heading of a first chapter with its title in two languages is 4); a last paragraph that differs at all SHALL be a disagreement. A bookmark of the PDF gives pages and no paragraph: it SHALL NOT be counted among the methods that give the same paragraphs, and when it is the only answer beside the first way the verdict SHALL be "within the tolerance" with words of its own, never agreement.

The check of a dossier page against rules SHALL have verdicts of its own: no rule that could be tested is broken; a rule is broken; no rule could be tested.

#### Scenario: The first way includes a chapter heading
- **WHEN** the first way starts at the heading of the first chapter and the run of articles starts at article 1, four blocks later, and both end at the same paragraph
- **THEN** the verdict is "within the tolerance" (6 blocks at the start, none at the end), not agreement

#### Scenario: A last paragraph that differs
- **WHEN** the wording shared with the adopted text ends two blocks before the last paragraph the first way gives, because the last article was amended
- **THEN** the verdict is disagreement, and the summary says which method ends earlier and by how many blocks

#### Scenario: Only a bookmark beside the first way
- **WHEN** no other method gives paragraphs and the first way's text starts on the first page of the part the PDF marks as the bill and ends inside it
- **THEN** the verdict is "within the tolerance", the summary says that pages and no paragraph were compared, and no page says that methods agree

#### Scenario: A bookmark among several methods
- **WHEN** three methods give the same first and last paragraph and the bookmark gives the pages they lie on
- **THEN** the row and the line on the dossier page say that three methods agree and name the bookmark apart

#### Scenario: A dossier page against the rules
- **WHEN** a dossier page breaks none of the rules that could be tested
- **THEN** the verdict is "no rule is broken", with how many rules could be tested, and the row is not counted among the rows on which methods agree

#### Scenario: Articles run on after what the first way takes for an annex
- **WHEN** the first way ends a version at an annex heading and numbered articles follow it
- **THEN** the verdict is disagreement, the summary says which method differs and by how many blocks, and names the one method without which the others agree

#### Scenario: A bookmark on another part of the file
- **WHEN** the PDF's bookmark puts the bill on other pages than those the other methods place the text on
- **THEN** the verdict is disagreement

#### Scenario: Stored text read backwards
- **WHEN** the stored lines of a page hold the same letters as the second reading but do not stand in it as runs
- **THEN** the verdict is disagreement and the lines whose mirror image stands in the second reading are counted as read backwards

#### Scenario: The sources differ, with one printed value
- **WHEN** an outcome names the verdict "the sources differ" with one printed value, or with two values from the same source, or with values that are the same, or with a value that only one reading gives
- **THEN** it is refused, nothing is stored for the unit, and the command names the unit as failed

#### Scenario: The sources differ, with two printed values
- **WHEN** the dossier page prints one date and the cover another, each read by two readings of its source
- **THEN** the row is stored as "the sources differ" with both values, their sources, places and readings

#### Scenario: A document that only points to another, not comparable
- **WHEN** a document says its text is that of another document
- **THEN** the row is not comparable with the reason class `pointer` and its summary says so in a sentence

#### Scenario: Not comparable without a reason
- **WHEN** an outcome is not comparable and names no reason class, or names one its check does not list
- **THEN** it is refused and nothing is stored for the unit

### Requirement: The cross-checks are made by an offline, resumable command
The command `cross_check <legislature>` SHALL compute the units of every check, or of the checks and the dossier named, from stored rows and stored copies only, without any request to an official site. Each check's units and verdict rules SHALL be kept in a file of their own with the tolerances of that check and a rules version of their own (`<check>-rules-0.1`; for the checks of the sittings `sittings-rules-0.1`), and the digest of each unit SHALL hold that check's rules version and no version shared by all checks, so that a change to one check's rules computes that check again and no other. A unit whose stored row was made from the same inputs by the same method and rules versions SHALL NOT be computed again; each unit SHALL be stored in a transaction of its own. A run over a whole legislature SHALL remove the rows of units that no longer exist. The command SHALL print, per check, how many units were computed and the stored totals per verdict (the rules check apart, in its own words), with the rows not comparable counted per reason class and the rows whose sources differ, and SHALL end with an error when it could not run (no dossier of the legislature, an unknown dossier or check), when a stored copy it needs cannot be read, when an outcome was refused, or when a unit fails for a reason nobody foresaw; in the last three cases the other units and checks SHALL still be computed and the failed unit named with the error. A check named twice SHALL run once. A dossier that lists several documents of the other house under one number SHALL keep one row for each. A disagreement is a result and no error.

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

#### Scenario: A file with a page the second reader cannot load
- **WHEN** the second reader opens a stored file and cannot load one of its pages
- **THEN** the unit is stored as not comparable with the page named, and the run goes on

#### Scenario: An error nobody foresaw
- **WHEN** the computation of one unit raises an error the command does not know
- **THEN** nothing is stored for that unit, the other units and the later checks are computed, and the command ends with an error naming the unit and the error

#### Scenario: Several Senate documents with one number
- **WHEN** a dossier lists two documents of the Senate that are both numbered 001 and the text of each is stored
- **THEN** each has a row of its own under its full code, and a second run computes nothing

#### Scenario: No request
- **WHEN** the command runs
- **THEN** the fetcher is never called

#### Scenario: One check's rules change
- **WHEN** the rules version of the check of the text read from the PDF changes
- **THEN** the next run computes the units of that check again and finds the rows of every other check current

#### Scenario: Totals by reason
- **WHEN** a check has rows that are not comparable for two reasons
- **THEN** its line of totals gives the number of each reason class after the number not comparable, and the number of rows whose sources differ

### Requirement: A page lists the checks with disagreements first
The page `/checks/<legislature>/` SHALL show, per check, how many units have each verdict, the rows whose sources differ among them, each count opening its rows, and by default the disagreements of the start-and-end check with the largest difference first. The rules check SHALL be counted in a table of its own, headed as one source and no second method, with its own verdicts, and each of its rows SHALL carry that statement beside it in every view. Each row SHALL show the methods' answers side by side with their versions, the reason where a method gave none, and links to the dossier, the document's text on the site, the comparison and the official PDF or dossier page. A row whose sources differ SHALL show each printed value with its source, its place and the readings that give it; a row that is not comparable SHALL say its reason class in words. The page SHALL say what agreement is and is not, what "the sources differ" means and that nothing is corrected by it, which reason classes each check states, what each check's methods share, when the rows were made, and that a text stored since then is not checked until the command runs again. Unknown parameters, checks or verdicts SHALL be refused; an unknown dossier or legislature is "not found".

#### Scenario: Disagreements first
- **WHEN** the page is opened without parameters
- **THEN** it lists the rows of the start-and-end check on which the methods disagree, the largest difference first

#### Scenario: One dossier
- **WHEN** the page is asked for one dossier
- **THEN** it lists every check of that dossier, of every verdict

#### Scenario: Rows of the rules check
- **WHEN** the rows of the rules check are listed, or all checks of one dossier
- **THEN** each such row reads "no rule is broken" or "a rule is broken", says beside it that it has one source and is no second reading, and shows a rule the page prints no values for as not tested

#### Scenario: Nothing stored
- **WHEN** no cross-check is stored for the legislature
- **THEN** the page says so and names the command

#### Scenario: A row whose sources differ
- **WHEN** a row of the check of a document's number and date has the verdict "the sources differ"
- **THEN** its list and the view of its dossier show it as "the sources differ", with the date of the dossier page and the date of the cover, each with its place and readings

### Requirement: The sitting checks are shown as agreement of program methods
The page of a sitting SHALL show its two rows with the wording "program methods agree", "the program methods disagree" or "the sources differ" (with each printed value, its source and place), each method and what the methods share, and the statement that agreement is evidence and not proof and that no person has looked. The page of checks of a legislature SHALL count the sitting checks in a table of their own, with the rows whose sources differ, and link to the sittings. Neither SHALL use the word "verified".

#### Scenario: Sitting page
- **WHEN** the checks of a sitting are stored
- **THEN** its page shows both questions with the verdict in those words and the methods

#### Scenario: A sitting whose sources differ
- **WHEN** the counts check of a sitting has the verdict "the sources differ"
- **THEN** its page says that the sources differ and shows the counts of the body and of the annex with their places
