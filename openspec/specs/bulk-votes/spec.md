# bulk-votes Specification

## Purpose
Read every numbered vote of the plenary sittings of a legislature from the Chamber's integral reports: which sittings are listed and which reports are asked of the Chamber's site and how, how a report is read into votes, questions and ballots, what is stored as not read or refused instead of guessed, how a vote is tied to a dossier by a printed document number only, and how a reader of the site can tell that software, and no editor, read a vote.

## Requirements

### Requirement: The plenary sittings of a legislature are listed from the Chamber's own list
The command `import_votes <legislature>` SHALL obtain the Chamber's list of the integral reports of the plenary sittings of that legislature through the bounded fetcher, store it as a snapshot, and store one row per sitting with its number, date, day and state of the report as printed, and the address of its report. A list with a row the reader cannot read (a number or date that is not one, a number twice, an address that does not fit the sitting) SHALL be refused whole, and nothing of it stored. When the list cannot be obtained or read, the command SHALL stop with an error and ask for no report, whether or not a list is stored from an earlier run: a site that does not give its list is not asked for 150 reports. The error SHALL name `--archive-only`, which works from the list as stored and makes no request.

#### Scenario: List read
- **WHEN** the list prints four sittings, one of them without a report yet
- **THEN** four rows are stored with their printed state, and the one without a report is counted as not available and never requested

#### Scenario: A row that cannot be read
- **WHEN** one row of the list prints a date that is no date
- **THEN** the list is refused with the row named and no sitting is stored from it

#### Scenario: The list is not obtained and one is stored
- **WHEN** an earlier run stored the list and the request for the list now fails
- **THEN** the command stops with an error that names `--archive-only`, and no report is asked for

### Requirement: Each report is read once, through the bounded fetcher, one sitting at a time
For every listed sitting whose report is available the command SHALL take the report from the archive when a copy is stored and ask the official site otherwise (allow-listed address, size limit, the policy's pause between requests), store the snapshot, and read and store the sitting in a transaction of its own. A sitting already read SHALL NOT be requested again unless the list prints another state of its report than at the last reading or `--refetch` is given. A sitting whose file was refused was not read: the next run SHALL ask the site for its report again, after a newer version of the reader has first tried the stored copy without a request. The command SHALL accept `--from`, `--to` and `--limit` (requests in this run), `--list-only`, `--archive-only` (no request for a report) and `--dry-run`, which SHALL print the number of requests and the duration at the policy's pause without any request and without writing, and SHALL say how many of the reports to ask for were refused by an earlier run and how many votes of the range are stored as not read. It SHALL write one line per sitting to a JSONL log and stop after a number of failed requests or refused reports in a row. It SHALL end with an error when a request failed, and for as long as, for a sitting in the range given, a file is stored as refused or a vote is stored as not read, whichever run stored it: every run SHALL print those counts with the numbers of the sittings, so that a second run does not end clean while something is not read. A sitting read for a case file SHALL NOT be touched.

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

#### Scenario: A second run while a vote is not read
- **WHEN** the command runs again, every sitting is up to date and one vote of the range is stored as not read
- **THEN** no report is asked for, the run prints the sitting of that vote and ends with an error

#### Scenario: A refused file is asked for again
- **WHEN** the site answered a request with a page that is not the report, and the next run finds the report there
- **THEN** the next run asks for that sitting again, reads it, and the sitting is no longer stored as refused

### Requirement: Every numbered vote of a report is read from its printed markers
The reader SHALL find the votes of a report from the markers the report prints: the vote marker with its number in the body, the count printed at the vote, the heading of each list in the annex, the labels of the answers and the names between them. It SHALL read the layouts of legislature 56 (headings as heading elements or as paragraph styles, a table of contents before the date, the two languages of the annex heading in either order) and of legislature 55. For each vote it SHALL store the number in the sitting, the counts printed at the vote and with the list, the names per answer as printed, and, for the vote and for every further question the house applied its result to, the question and the agenda heading as printed in both languages, the sentence stating the result when it stands right after the vote, and the anchor of the heading in the official file. An electronic count, for which the report prints the number of supporters and no names, SHALL be stored as a count without ballots. A marker SHALL be read in either order of its two words ("(Stemming/vote 12)", "(Vote/stemming 12)"), with or without spaces between its parts ("(Stemming/vote1 )"), and the marker of an electronic count ("(Elektronische telling/comptage électronique 1)") SHALL state that form. A heading of the annex SHALL be read in either language order, with any dash and with or without spaces around it and before its number; a status printed in brackets after it SHALL be read: "(geannuleerd/annulé)" marks the vote annulled, and any other status makes the vote not read with that status in the reason. A vote the report states annulled, in the annex or by a sentence of the body ("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)"), SHALL be stored with the status "annulled", no counts and no ballots, whatever names are printed under it; such a sentence SHALL NOT be taken for a remark about a vote. A list of names SHALL end at any paragraph shaped like a heading (":" and a number at its end); a heading of that shape that the reader does not know SHALL be listed with the sitting, and the paragraphs under it SHALL NOT be read. The section of electronic counts ("ELEKTRONISCHE TELLING / COMPTAGE ELECTRONIQUE") SHALL open the annex as the section of the lists of names does, whatever sentence before it says that the report has no annex. The form of a vote SHALL be what the report states: by the words of its marker, its block of counts or the sentence of an electronic count in the body, otherwise by its heading in the annex; where the body and the annex state different forms the vote SHALL be not read. A question SHALL be marked as carried over only when the question whether the result of an earlier vote also holds stands before its marker, in any wording the report prints it ("de vorige stemming" / "du vote précédent", "een vorige stemming" / "d’un vote précédent", or a vote named by its number), also when the vote is then not read. Where the question names no vote and the marker's vote is not the vote taken just before it, the vote SHALL be not read with that reason. The reader SHALL NOT use the cross-check's recogniser or import anything from it. Counts per language group SHALL be stored where the report prints them. The reader SHALL NOT take any text from script or style elements of the file.

#### Scenario: Result applied to further questions
- **WHEN** the report prints one vote and then asks twice whether its result may hold for the next amendment
- **THEN** one vote is stored with three questions, the last two marked as carried over, and the names are stored once

#### Scenario: Electronic count
- **WHEN** the report prints "(Stemming/vote 4)" with a single figure and the annex lists it under the heading of electronic counts
- **THEN** vote 4 is stored as a count with that figure, without names, and is counted as read

#### Scenario: Two layouts
- **WHEN** the same sitting is printed in the layout used up to sitting 79 and in the one used from sitting 80
- **THEN** the same votes, counts, names and questions are read

#### Scenario: A marker with its words turned round
- **WHEN** a vote is taken under "(Stemming/vote 61)" and the house applies its result to 14 further amendments under "(Vote/stemming 61)"
- **THEN** vote 61 is stored with 15 questions, 14 of them carried over, and nothing is listed as not placed

#### Scenario: A count heading printed French first
- **WHEN** the annex heads an electronic count "Comptage électronique – Elektronische telling: 2" right after the names of vote 1
- **THEN** vote 1 keeps its names, and vote 2 is read as a count with its figure from the annex

#### Scenario: A quorum count
- **WHEN** the body marks "(Elektronische telling/comptage électronique 1)", states the result only as green lights, prints "Dit verslag heeft geen bijlage." and then the section of electronic counts with "Ja 76 Oui"
- **THEN** vote 1 is stored as a count with 76 from the annex, not read, the reason naming the missing sentence of the count, and not carried over

#### Scenario: An annulled vote
- **WHEN** the body states "(Stemming nr. 43 is geannuleerd.)" and "(Le vote n° 43 est annulé.)" after vote 42, and the annex heads "Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)" over a full list
- **THEN** vote 43 is stored as annulled without counts or ballots, and vote 42 keeps its names and no remark

#### Scenario: A marker without counts and without the question about an earlier result
- **WHEN** a marker follows "Uitslag van de stemming" and is followed only by a sentence that the quorum was not reached
- **THEN** the vote is not read and its question is not marked as carried over

#### Scenario: The question about a previous vote that it does not name
- **WHEN** after vote 2 is taken, "Mag de uitslag van een vorige stemming ook gelden voor deze stemming? (Ja)" and "Peut-on considérer que le résultat d’un vote précédent est valable pour celui-ci? (Oui)" stand before the marker of vote 1 (sitting 102, vote 37)
- **THEN** the question keeps its own text and document number and is marked as carried over, no note says it was put to no vote, and vote 1 is not read because it is not the vote taken just before the marker

### Requirement: A vote that does not add up is stored as not read
A vote SHALL be stored as read only when the number of names printed under each answer equals the count printed with the list and the count printed at the vote. A vote whose counts differ, whose names cannot be read, that has no list of names, whose marker fits no rule, or that appears in the annex and not in the body SHALL be stored as not read with the reason in words, without ballots and without any count taken from its names, and SHALL be counted. A file that is not a report, that prints no date line of a sitting, that prints another date than the list gives for the sitting, or that names another sitting SHALL be refused whole with the reason, and no vote stored from it: a page without a date line SHALL NOT be stored as a sitting without votes, however long it is. A refused file SHALL leave no vote read by software stored for the sitting, also when an earlier copy of the report had been read; the sitting is asked for again by the next run.

#### Scenario: One name missing
- **WHEN** the list prints "Ja 3" and two names stand under it
- **THEN** the vote is stored as not read, the reason gives both figures, and no ballot is stored for it

#### Scenario: Report without an annex
- **WHEN** a report prints a vote with its counts and has no annex of names
- **THEN** the vote is stored as not read with the counts printed at the vote and that reason

#### Scenario: Wrong date
- **WHEN** the report is dated a day other than the list gives for that sitting
- **THEN** the report is refused, no vote of it is stored and the sitting's page gives the reason

#### Scenario: A page without a date line
- **WHEN** the site answers with fourteen paragraphs of a maintenance notice that print no date of a sitting
- **THEN** the file is refused with that reason, and the sitting is not shown as read without votes

### Requirement: Origin and printed remarks
A vote read in bulk SHALL carry the origin "software" and the version of the reader; the roll calls of case files SHALL keep the origin "editor". A note the report prints after a vote about how a member voted or meant to vote SHALL be stored and shown as printed and SHALL NOT change any ballot. A note in brackets SHALL be taken for a vote only when it stands right after that vote: within a fixed number of paragraphs after its counts and before the next numbered speech. A note of that kind printed anywhere else SHALL be attached to no vote and listed with the sitting as text the reader could not place. A name SHALL be stored as printed for the legislature; it SHALL NOT be joined to a political group. After `match_names` a name SHALL link to a person's page only where the person lookup joined the printed text to exactly one person of the legislature, and the list SHALL say that such a link was made by software and not checked by an editor; every other name SHALL be shown as printed.

#### Scenario: Printed remark
- **WHEN** the report prints after vote 2 that a member voted as her group
- **THEN** the remark is shown with vote 2 as printed, with the statement that it is not applied, and the ballots are those of the printed list

#### Scenario: A bracket many speeches later
- **WHEN** fourteen speeches after vote 1 the report prints "(Over de motie wordt later gestemd.)"
- **THEN** vote 1 has no remark from it, and the sentence is listed with the sitting as not placed

#### Scenario: Matched name under a vote
- **WHEN** the names were matched and the annex prints "Van Tester Cor", the name of exactly one person, and "Sample", which two persons fit
- **THEN** the first name links to the person's page and the second is shown as printed without a link

### Requirement: A vote is linked to a dossier only by a printed document number
The system SHALL store, for each question, the document references the report prints in the question, or, when no question is printed for the vote, in the agenda heading above it, each as printed with the dossier number it names and where it was printed. A question SHALL be shown under a dossier only when such a reference names the dossier's number in the sitting's legislature. No link SHALL be made from a date, a title or the order of the agenda. A printed question SHALL be taken for the question of a vote only when nothing but the sentences of the voting itself stands between it and the marker of that vote; a question followed by other text was put to no numbered vote and SHALL be listed with the sitting, and a vote that follows it under the same heading without a question of its own SHALL be stored without reference and without kind, not taken from the heading either. A bracket of the shape of a reference whose number after the stroke has more than three digits (a pair of years, another numbered act) SHALL NOT be stored as a reference and SHALL be listed with the sitting. What was voted on (amendment, article, point, whole text, motion) SHALL be stored only when the first words of the printed line say so, with those words; otherwise it SHALL be shown as "kind not stated". Coverage SHALL count the questions that print the number of exactly one stored dossier, of more than one, of none that is stored, and no number at all.

#### Scenario: Number in the question
- **WHEN** the question reads "Stemming over amendement nr. 1 ... (1550/8)"
- **THEN** the question is stored with kind "amendment", the printed words as evidence and the reference "(1550/8)", and is shown on the Votes page of dossier 1550

#### Scenario: Motion without a number
- **WHEN** a vote stands under a heading of motions that prints no document number
- **THEN** it is stored and shown on the sitting's page and under no dossier

#### Scenario: A question that was not put to a numbered vote
- **WHEN** the report prints "Stemming over amendement nr. 1 ... (1550/8)", then that the amendment is withdrawn, then a vote without a question of its own
- **THEN** the vote is stored as read without that question, with no reference and kind not stated, and the sitting lists the question as put to no vote

#### Scenario: A pair of years in brackets
- **WHEN** a heading prints "(2024/2025)" and "(1619/7+8)" and no question is printed
- **THEN** only "(1619/7+8)" is stored as a reference, and "(2024/2025)" is listed with the sitting as not read as a document

#### Scenario: Two numbers
- **WHEN** a heading prints "(1551/3)" and "(1552/2)" and no question is printed
- **THEN** both references are stored, the vote is shown under each of the two dossiers that is stored, and it is counted as printing more than one number when both are

### Requirement: Pages of sittings
The system SHALL serve a list of the plenary sittings of a legislature and a page per sitting. The list SHALL show for each sitting its date, the state of its report as the Chamber lists it, a link to the official report, and what this site holds of it (read with its counts, the votes annulled among them, not read yet, refused, not published, read for a case file). The page of a sitting read in bulk SHALL state that the votes were read by software and not checked by an editor, and show every vote with its counts, its questions, headings and results as printed, the printed references with the dossiers they name, the names per answer as printed, the votes that were not read with their reasons and without names, the votes the report states annulled under a heading of their own, with where the report says so and no count or name, and, under a heading of their own, the texts of the report the reader gave to no vote, each with the reason. It SHALL NOT show any total per political group or per person, and counts per language group only where the report prints them. A legislature or sitting of which nothing is stored or listed SHALL answer "not found".

#### Scenario: Sitting read in bulk
- **WHEN** a reader opens the page of a sitting with five votes read
- **THEN** the notice, the five votes with their names and the link to the official report are shown, and no name is a link

#### Scenario: Sitting of a case file
- **WHEN** a reader opens the page of a sitting read for a case file
- **THEN** the page says that only the votes of that dossier are stored and links to the dossier's Votes page

#### Scenario: Unknown sitting
- **WHEN** a reader asks for a sitting that is neither stored nor listed
- **THEN** the answer is "not found"
