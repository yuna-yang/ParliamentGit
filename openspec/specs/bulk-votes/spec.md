# bulk-votes Specification

## Purpose
Read every numbered vote of the plenary sittings of a legislature from the Chamber's integral reports: which sittings are listed and which reports are asked of the Chamber's site and how, how a report is read into votes, questions and ballots, what is stored as not read or refused instead of guessed, how a vote is tied to a dossier by a printed document number only, and how a reader of the site can tell that software, and no editor, read a vote.

## Requirements

### Requirement: The plenary sittings of a legislature are listed from the Chamber's own list
The command `import_votes <legislature>` SHALL obtain the Chamber's list of the integral reports of the plenary sittings of that legislature through the bounded fetcher, store it as a snapshot, and store one row per sitting with its number, date, day and state of the report as printed, and the address of its report. A list with a row the reader cannot read (a number or date that is not one, a number twice, an address that does not fit the sitting) SHALL be refused whole, and nothing of it stored. When the list cannot be obtained and none is stored, the command SHALL stop with an error; when one is stored, the run SHALL go on from it and say so.

#### Scenario: List read
- **WHEN** the list prints four sittings, one of them without a report yet
- **THEN** four rows are stored with their printed state, and the one without a report is counted as not available and never requested

#### Scenario: A row that cannot be read
- **WHEN** one row of the list prints a date that is no date
- **THEN** the list is refused with the row named and no sitting is stored from it

### Requirement: Each report is read once, through the bounded fetcher, one sitting at a time
For every listed sitting whose report is available the command SHALL take the report from the archive when a copy is stored and ask the official site otherwise (allow-listed address, size limit, the policy's pause between requests), store the snapshot, and read and store the sitting in a transaction of its own. A sitting already read SHALL NOT be requested again unless the list prints another state of its report than at the last reading or `--refetch` is given. The command SHALL accept `--from`, `--to` and `--limit` (requests in this run), `--list-only`, `--archive-only` (no request for a report) and `--dry-run`, which SHALL print the number of requests and the duration at the policy's pause without any request and without writing. It SHALL write one line per sitting to a JSONL log, stop after a number of failed requests or refused reports in a row, and end with an error when a request failed, a report was refused, or a vote was not read. A sitting read for a case file SHALL NOT be touched.

#### Scenario: Second run
- **WHEN** the command runs twice in a row and the list prints the same states
- **THEN** the second run asks for the list only and stores nothing new

#### Scenario: Dry run
- **WHEN** the command runs with `--dry-run` after the list was stored
- **THEN** it prints how many sittings are listed, up to date, in the archive, not available and to ask of the site, and the duration, and the fetcher is not called

#### Scenario: Interrupted run
- **WHEN** a run stops after two of three sittings
- **THEN** the next run reads only the third

#### Scenario: Case-file sitting
- **WHEN** a listed sitting was read for a case file
- **THEN** it is counted as an editor's and its roll calls, decisions and ballots are unchanged

#### Scenario: Something was not read
- **WHEN** a report holds a vote the reader stores as not read
- **THEN** the other votes and sittings are stored and the command ends with an error that names the count

### Requirement: Every numbered vote of a report is read from its printed markers
The reader SHALL find the votes of a report from the markers the report prints: the vote marker with its number in the body, the count printed at the vote, the heading of each list in the annex, the labels of the answers and the names between them. It SHALL read the layouts of legislature 56 (headings as heading elements or as paragraph styles, a table of contents before the date, the two languages of the annex heading in either order) and of legislature 55. For each vote it SHALL store the number in the sitting, the counts printed at the vote and with the list, the names per answer as printed, and, for the vote and for every further question the house applied its result to, the question and the agenda heading as printed in both languages, the sentence stating the result when it stands right after the vote, and the anchor of the heading in the official file. An electronic count, for which the report prints the number of supporters and no names, SHALL be stored as a count without ballots. Counts per language group SHALL be stored where the report prints them. The reader SHALL NOT take any text from script or style elements of the file.

#### Scenario: Result applied to further questions
- **WHEN** the report prints one vote and then asks twice whether its result may hold for the next amendment
- **THEN** one vote is stored with three questions, the last two marked as carried over, and the names are stored once

#### Scenario: Electronic count
- **WHEN** the report prints "(Stemming/vote 4)" with a single figure and the annex lists it under the heading of electronic counts
- **THEN** vote 4 is stored as a count with that figure, without names, and is counted as read

#### Scenario: Two layouts
- **WHEN** the same sitting is printed in the layout used up to sitting 79 and in the one used from sitting 80
- **THEN** the same votes, counts, names and questions are read

### Requirement: A vote that does not add up is stored as not read
A vote SHALL be stored as read only when the number of names printed under each answer equals the count printed with the list and the count printed at the vote. A vote whose counts differ, whose names cannot be read, that has no list of names, whose marker fits no rule, or that appears in the annex and not in the body SHALL be stored as not read with the reason in words, without ballots and without any count taken from its names, and SHALL be counted. A file that is not a report, that prints another date than the list gives for the sitting, or that names another sitting SHALL be refused whole with the reason, and no vote stored from it.

#### Scenario: One name missing
- **WHEN** the list prints "Ja 3" and two names stand under it
- **THEN** the vote is stored as not read, the reason gives both figures, and no ballot is stored for it

#### Scenario: Report without an annex
- **WHEN** a report prints a vote with its counts and has no annex of names
- **THEN** the vote is stored as not read with the counts printed at the vote and that reason

#### Scenario: Wrong date
- **WHEN** the report is dated a day other than the list gives for that sitting
- **THEN** the report is refused, no vote of it is stored and the sitting's page gives the reason

### Requirement: Origin and printed remarks
A vote read in bulk SHALL carry the origin "software" and the version of the reader; the roll calls of case files SHALL keep the origin "editor". A note the report prints after a vote about how a member voted or meant to vote SHALL be stored and shown as printed and SHALL NOT change any ballot. A name SHALL be stored as printed for the legislature; it SHALL NOT be joined to a person's page or to a political group.

#### Scenario: Printed remark
- **WHEN** the report prints after vote 2 that a member voted as her group
- **THEN** the remark is shown with vote 2 as printed, with the statement that it is not applied, and the ballots are those of the printed list

### Requirement: A vote is linked to a dossier only by a printed document number
The system SHALL store, for each question, the document references the report prints in the question, or, when no question is printed for the vote, in the agenda heading above it, each as printed with the dossier number it names and where it was printed. A question SHALL be shown under a dossier only when such a reference names the dossier's number in the sitting's legislature. No link SHALL be made from a date, a title or the order of the agenda. What was voted on (amendment, article, point, whole text, motion) SHALL be stored only when the first words of the printed line say so, with those words; otherwise it SHALL be shown as "kind not stated". Coverage SHALL count the questions that print the number of exactly one stored dossier, of more than one, of none that is stored, and no number at all.

#### Scenario: Number in the question
- **WHEN** the question reads "Stemming over amendement nr. 1 ... (1550/8)"
- **THEN** the question is stored with kind "amendment", the printed words as evidence and the reference "(1550/8)", and is shown on the Votes page of dossier 1550

#### Scenario: Motion without a number
- **WHEN** a vote stands under a heading of motions that prints no document number
- **THEN** it is stored and shown on the sitting's page and under no dossier

#### Scenario: Two numbers
- **WHEN** a heading prints "(1551/3)" and "(1552/2)" and no question is printed
- **THEN** both references are stored, the vote is shown under each of the two dossiers that is stored, and it is counted as printing more than one number when both are

### Requirement: Pages of sittings
The system SHALL serve a list of the plenary sittings of a legislature and a page per sitting. The list SHALL show for each sitting its date, the state of its report as the Chamber lists it, a link to the official report, and what this site holds of it (read with its counts, not read yet, refused, not published, read for a case file). The page of a sitting read in bulk SHALL state that the votes were read by software and not checked by an editor, and show every vote with its counts, its questions, headings and results as printed, the printed references with the dossiers they name, the names per answer as printed, and the votes that were not read with their reasons and without names. It SHALL NOT show any total per political group or per person, and counts per language group only where the report prints them. A legislature or sitting of which nothing is stored or listed SHALL answer "not found".

#### Scenario: Sitting read in bulk
- **WHEN** a reader opens the page of a sitting with five votes read
- **THEN** the notice, the five votes with their names and the link to the official report are shown, and no name is a link

#### Scenario: Sitting of a case file
- **WHEN** a reader opens the page of a sitting read for a case file
- **THEN** the page says that only the votes of that dossier are stored and links to the dossier's Votes page

#### Scenario: Unknown sitting
- **WHEN** a reader asks for a sitting that is neither stored nor listed
- **THEN** the answer is "not found"
