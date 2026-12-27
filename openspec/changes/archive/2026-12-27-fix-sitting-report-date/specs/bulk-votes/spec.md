## MODIFIED Requirements

### Requirement: Each report is read once, through the bounded fetcher, one sitting at a time
For every listed sitting whose report is available the command SHALL take the report from the archive when a copy is stored and ask the official site otherwise (allow-listed address, size limit, the policy's pause between requests), store the snapshot, and read and store the sitting in a transaction of its own. A sitting already read SHALL NOT be requested again unless the list prints another state of its report than at the last reading or `--refetch` is given. A sitting whose file was refused was not read: the next run SHALL ask the site for its report again, after a newer version of the reader, or a newer rule for taking a file as the report of its sitting, has first tried the stored copy without a request. The command SHALL accept `--from`, `--to` and `--limit` (requests in this run), `--list-only`, `--archive-only` (no request for a report) and `--dry-run`, which SHALL print the number of requests and the duration at the policy's pause without any request and without writing, and SHALL say how many of the reports to ask for were refused by an earlier run and how many votes of the range are stored as not read. It SHALL write one line per sitting to a JSONL log and stop after a number of failed requests or refused reports in a row. It SHALL end with an error when a request failed, and for as long as, for a sitting in the range given, a file is stored as refused or a vote is stored as not read, whichever run stored it: every run SHALL print those counts with the numbers of the sittings, so that a second run does not end clean while something is not read. A sitting read for a case file SHALL NOT be touched.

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

#### Scenario: A file refused under the earlier rule is read again from the archive
- **WHEN** the report of sitting 78 was refused because its date line differs from the list, and the database is migrated to the rule that reads its closing line
- **THEN** `import_votes 56 --archive-only` reads the stored copy again without a request, and the sitting is no longer stored as refused

#### Scenario: A refused file is asked for again
- **WHEN** the site answered a request with a page that is not the report, and the next run finds the report there
- **THEN** the next run asks for that sitting again, reads it, and the sitting is no longer stored as refused

### Requirement: A vote that does not add up is stored as not read
A problem SHALL mark the smallest unit it touches: a question, the names of a vote, or the vote. A vote SHALL be stored with ballots only when the number of names printed under each answer equals the count printed with the list. A vote whose names cannot be read, whose list is shorter than its count in the middle of the annex, that has no list of names in an annex that exists, whose marker fits no rule, or that appears in the annex and not in the body SHALL be stored as not read with the reason in words, without ballots and without any count taken from its names, and SHALL be counted. Where the report itself prints no names for a vote whose counts it prints (it has no annex section; the annex states that the detail of the vote is not available for technical reasons; the file ends after a count with no name under it), the vote SHALL be read with its counts, without ballots, and with the reason the names are not printed. Where the report prints two different values for one vote (the counts at the vote and with the list; a total that is not the sum of the counts; the members who took part and a total; the references of the Dutch and the French question), the vote SHALL be read, both values SHALL be kept with their source and place and a note in words ("printed total 141; the counts add up to 145"), the ballots SHALL be the names printed with the list, and nothing SHALL be corrected. A file that is not a report, that prints no date line of a sitting, that prints another date than the list gives for the sitting and does not print the listed date in its own closing line, or that names another sitting SHALL be refused whole with the reason, and no vote stored from it: a page without a date line SHALL NOT be stored as a sitting without votes, however long it is. The closing line SHALL be a whole paragraph "De vergadering wordt gesloten [op] <weekday> <day> <month> [<year>] om hh.mm uur."; the listed date SHALL be later than the date line, and the closing line's weekday, day and month SHALL be those of the listed date and its year, when printed, the listed year; every dated closing line of the report SHALL print the same date. The listed date printed anywhere else ("Volgende vergadering …", a speech) SHALL NOT take the file. A file taken this way SHALL be stored under the listed date with the date of its date line kept beside it, and the reason of a refusal SHALL name the closing date found, if any. A refused file SHALL leave no vote read by software stored for the sitting, also when an earlier copy of the report had been read; the sitting is asked for again by the next run.

#### Scenario: One name missing
- **WHEN** the list prints "Ja 3" and two names stand under it
- **THEN** the vote is stored as not read, the reason gives both figures, and no ballot is stored for it

#### Scenario: Report without an annex
- **WHEN** a report prints a vote with its counts and has no annex of names
- **THEN** the vote is read with the counts printed at the vote, no ballot, and the reason that the report prints no names, and the dossier's Votes page says the names are not printed and points to no list of them

#### Scenario: A count printed once
- **WHEN** a report without annex prints "Uitslag van de telling: 80 leden hebben JA geantwoord." under a marker
- **THEN** the count is read with 80 as its figure at the vote, and it is not stored as agreeing: the counts agree only where the report prints them twice, at the vote and in the annex, and they are equal

#### Scenario: Names not available for technical reasons
- **WHEN** the annex heads vote 4, prints "Wegens technische redenen is het detail van de stemming niet beschikbaar." and its counts without names
- **THEN** vote 4 is read with the counts of the body and of the annex, no ballot, and that reason

#### Scenario: Body and annex differ
- **WHEN** the body prints 126/7/0 and the annex 126/0/7 with seven names under abstentions
- **THEN** the vote is read with both sets of counts kept, a conflict naming the body and the annex with their paragraphs, and the ballots of the annex

#### Scenario: A misprinted total
- **WHEN** the body prints 126, 0, 19 and the total 141, and the annex lists 126, 0 and 19 names
- **THEN** the vote is read with its ballots, and a conflict says "printed total 141; the counts add up to 145"

#### Scenario: Wrong date
- **WHEN** the report is dated a day other than the list gives for that sitting, and no closing line of it prints the listed date
- **THEN** the report is refused, no vote of it is stored and the sitting's page gives the reason

#### Scenario: A sitting resumed and closed on the listed day
- **WHEN** the list gives 2025-11-28 for sitting 78, the report prints "Donderdag 27 november 2025" at its top and ends with "De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur."
- **THEN** the report is read (it numbers no vote), the sitting is stored under 2025-11-28 with the report's date 2025-11-27 beside it, and nothing is refused

#### Scenario: The listed date only as the next sitting
- **WHEN** the report is dated 2025-11-27, the list gives 2025-11-28, and the report prints "De vergadering wordt gesloten. Volgende vergadering vrijdag 28 november 2025 om 13.45 uur." and no dated closing line
- **THEN** the report is refused

#### Scenario: A closing line that does not fit the listed date
- **WHEN** the closing line prints another day, a weekday that is not the listed date's, or another year
- **THEN** the report is refused and the reason names the closing date printed

#### Scenario: A page without a date line
- **WHEN** the site answers with fourteen paragraphs of a maintenance notice that print no date of a sitting
- **THEN** the file is refused with that reason, and the sitting is not shown as read without votes

### Requirement: Pages of sittings
The system SHALL serve a list of the plenary sittings of a legislature and a page per sitting. The list SHALL show for each sitting its date, the state of its report as the Chamber lists it, a link to the official report, and what this site holds of it (read with its counts, the votes annulled among them, not read yet, refused, not published, read for a case file). The page of a sitting read in bulk SHALL show, when the report is dated a day other than the date of the sitting, both dates and that the report's closing line prints the listed one. It SHALL state that the votes were read by software and not checked by an editor, and show every vote with its counts, its questions, headings and results as printed, the printed references with the dossiers they name, the names per answer as printed, the votes that were not read with their reasons and without names, the votes the report states annulled under a heading of their own, with where the report says so and no count or name, a vote without quorum as "quorum not reached, n took part", the values the report prints twice for a vote ("the sources differ") with both values, the reason the names of a vote are not printed, and a question marked as not read with its reason, and, under a heading of their own, the texts of the report the reader gave to no vote, each with the reason. It SHALL NOT show any total per political group or per person, and counts per language group only where the report prints them. A legislature or sitting of which nothing is stored or listed SHALL answer "not found".

#### Scenario: Sitting read in bulk
- **WHEN** a reader opens the page of a sitting with five votes read
- **THEN** the notice, the five votes with their names and the link to the official report are shown, and no name is a link

#### Scenario: Sitting of a case file
- **WHEN** a reader opens the page of a sitting read for a case file
- **THEN** the page says that only the votes of that dossier are stored and links to the dossier's Votes page

#### Scenario: Unknown sitting
- **WHEN** a reader asks for a sitting that is neither stored nor listed
- **THEN** the answer is "not found"
