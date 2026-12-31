## MODIFIED Requirements

### Requirement: Verdicts are agreement, tolerance, disagreement or not comparable
The system SHALL store for every unit (one dossier or one document under one check) of a check with more than one method one of five verdicts: all methods that answered give the same answer; they differ by no more than the tolerance stated for the check; they differ by more; the sources differ; or fewer than two methods answered, with the reason. A result within the tolerance SHALL never be counted or worded as agreement. Each tolerance SHALL be stated with the measurement it comes from. The wording everywhere SHALL be that methods agree, never that anything is verified or checked by a person.

The verdict "the sources differ" (`conflict`) SHALL be stored only when the Chamber's own documents print two different values and the methods read each of them right: each value comes from a different printed source, named from one fixed list so that one document cannot pass as two (dossier page and cover; body and annex; Dutch and French column; dossier page and sheet; sheet and register), within each source the methods reading it agree or a second reading of that source confirms the value, and `detail.printed` lists each value with its source, its place (page and block, or line) and the readings that give it; readings that differ only in case or spacing SHALL count as one, and values that differ only in spacing as the same. An outcome that names this verdict without at least two such values from different sources, or with a source outside the list, SHALL be refused and nothing stored for its unit. A check with one source SHALL never have this verdict, and no check SHALL store a verdict it cannot have. It SHALL never be counted or worded as agreement or as disagreement, and nothing SHALL be corrected by it.

A row that is not comparable SHALL carry `detail.reason_class`, a fixed key from the list its check states, and a plain sentence in its summary. The key SHALL be taken from the branch of the code that could not compare, never from the words of a message. An outcome that is not comparable without a reason class, an outcome of another verdict with one, and a reason class the check does not list SHALL be refused and nothing stored for its unit.

For where a version starts and ends there SHALL be no tolerance: a first or a last paragraph that differs at all SHALL be a disagreement. A range the shared wording leaves open at an amended edge SHALL be no difference for a paragraph inside it. A bookmark of the PDF gives pages and no paragraph: it SHALL NOT be counted among the methods that give the same paragraphs, and when it is the only answer beside the first way the verdict SHALL be "within the tolerance" with words of its own, never agreement.

The check of a dossier page against rules SHALL have verdicts of its own: no rule that could be tested is broken; a rule is broken; no rule could be tested.

#### Scenario: The first way includes a chapter heading
- **WHEN** the first way and the run of articles both start at the heading of the first chapter and end at the same paragraph
- **THEN** the verdict is agreement; a run that started at article 1 below that heading would be a disagreement

#### Scenario: A last paragraph that differs
- **WHEN** the run of articles ends two blocks after the last paragraph the first way gives
- **THEN** the verdict is disagreement, and the summary says which method ends later and by how many blocks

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
- **WHEN** an outcome names the verdict "the sources differ" with one printed value, or with two values from the same source (also when spelled two ways), or from a source outside the list, or with values that are the same, or with a value that only one reading gives (also when that reading is spelled two ways)
- **THEN** it is refused, nothing is stored for the unit, and the command names the unit as failed

#### Scenario: The rules check says the sources differ
- **WHEN** the rules of a dossier page, which have one source, return the verdict "the sources differ"
- **THEN** the outcome is refused, nothing is stored for the unit, and the command names the unit as failed; the line of the rules check therefore has no count of rows whose sources differ

#### Scenario: The sources differ, with two printed values
- **WHEN** the dossier page prints one date and the cover another, each read by two readings of its source
- **THEN** the row is stored as "the sources differ" with both values, their sources, places and readings

#### Scenario: A document that only points to another, not comparable
- **WHEN** a document says its text is that of another document
- **THEN** the row is not comparable with the reason class `pointer` and its summary says so in a sentence

#### Scenario: Not comparable without a reason
- **WHEN** an outcome is not comparable and names no reason class, or names one its check does not list
- **THEN** it is refused and nothing is stored for the unit

### Requirement: A range contradicts what lies outside it
A paragraph outside the range SHALL be a difference. A row SHALL name one method as the only one that differs only when two others give the paragraphs, a range not counting as one of the two. A bookmark SHALL be compared with the range, not with the run.

#### Scenario: A version cut short
- **WHEN** the stored version ends inside wording that both documents hold
- **THEN** the row is a disagreement

## ADDED Requirements

### Requirement: The run of articles starts at the headings of the first division
The run of numbered articles SHALL start at the farthest heading above article 1 that numbers a first division (1, I, 1er, eerste, premier, een) in its first two words, reached over headings and titles and never across a sentence or a paragraph printed around a text. A number further on in a title, in a date, a decimal or a fraction SHALL NOT count.

#### Scenario: Book, title and chapter
- **WHEN** "TITEL 1", its title and "HOOFDSTUK 1" stand above article 1 in both languages
- **THEN** the run starts at "TITEL 1"

#### Scenario: A type heading above the chapter
- **WHEN** "WETSVOORSTEL" stands above "HOOFDSTUK 1"
- **THEN** the run starts at "HOOFDSTUK 1"

#### Scenario: A title with an ordinal
- **WHEN** "Wetsontwerp betreffende de rechtbanken van eerste aanleg" stands above article 1
- **THEN** the run starts at article 1

### Requirement: Decimal article numbers are read by book
Where no run from a plain article 1 is closed, headings such as "Art. 1.12" SHALL be read as article 12 of book 1, and article 1 of the next book SHALL follow the last article of a book. A decimal number SHALL never be read as article 1.

#### Scenario: A bill that inserts articles into a code
- **WHEN** a bill has articles 1 and 2 of its own and quotes "Art. 1.1" of a code
- **THEN** the run follows the bill's own articles

### Requirement: The King's closing line and his order to publish are no text
A line "Gegeven te" or "Donné à" with a place and a date SHALL close a run with or without its comma, and the order to publish the law above it SHALL be left out. A date inside a sentence and the closing line of a treaty ("Gedaan te", "Fait à") without a comma SHALL close nothing.

#### Scenario: The order to publish
- **WHEN** "Kondigen deze wet af" stands between the last article and the dating line
- **THEN** the run ends at the last article
