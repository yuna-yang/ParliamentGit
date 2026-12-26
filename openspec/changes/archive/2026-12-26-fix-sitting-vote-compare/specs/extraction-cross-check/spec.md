## MODIFIED Requirements

### Requirement: The votes read in bulk are answered a second way per sitting
For every sitting read in bulk the command `cross_check <legislature>` SHALL answer two questions by the reader's stored rows and by a second program method written without the reader's functions, patterns or lists of labels, which reads the stored file as plain text, builds no paragraphs and compares each line in a normal form of its own (no spaces, accents folded, lower case), knowing a marker as a bracketed line of two label words in either order with a number and a heading of the annex as two label words joined by any dash in either order, ":" and a number, with a status in brackets. The first question is which votes the report numbers: the stored votes, the distinct markers in the body together with the votes a bracketed sentence of the body states annulled, and the headings of the lists in the annex; and for each vote how often the body marks it and how many of those markers carry an earlier result over, whether the annex heads it, its form where the body or the annex states one, whether it is annulled as the reader stores it and as the body or the annex states it, and the numbers from 1 to the highest without a gap, an annulled vote printed in the annex or stated annulled by the body being no gap, the series being checked up to a fixed ceiling above any sitting's number of votes and a number above that ceiling being named on its own and making the row disagree, never filled with gaps; a sign of a vote held that no marker numbers SHALL be listed and SHALL make the row disagree. A report that says it has no annex and in which neither a heading of a list nor the title of an annex stands SHALL leave the method of the annex without an answer, with that reason, and the other two methods SHALL be compared. The second question is, for every stored vote, what each place of the report prints: the reader's stored counts at the vote, the total printed with them, the members who took part, the counts printed in the annex and the stored ballots counted per answer, each against the second reading of the same place, which reads the counts and the total after a marker, the sentence or the green lights of an electronic count, in the lines right after the vote the members who took part and the statement that the quorum was not reached, in the annex the counts (after the sentence that the detail of the vote is not available, where one is printed) and the names counted, and the status the reader stores against the status the second reading finds. A value one reading gives and the other does not SHALL be a difference. An annulled vote SHALL NOT be compared on figures; the ballots of a vote whose names the reader stores as not printed SHALL NOT be compared, and the second reading SHALL then not count as many names as the annex prints counts; a vote not read SHALL be compared on what the reader stored for it. Where the two readings agree on every place, the body and the annex SHALL be compared: the counts at the vote against the counts in the annex, the printed total against the sum of the counts, the members who took part against the total; the differences so found SHALL be those the reader stores as printed twice differently (document numbers aside), or the row disagrees. A sitting with any difference between the readings SHALL disagree; a sitting whose only differences are between the body and the annex SHALL have the verdict "the sources differ", with two printed values, the body (its counts and printed total) and the annex (its counts and the number of names), each naming the votes, their places and both readings, and the votes and what differs SHALL be listed with the row. There SHALL be no tolerance. A sitting without a stored vote, one all of whose votes are not read, and one all of whose votes are annulled SHALL be stored as not comparable for the counts, each with its reason class. The rows SHALL be stored per sitting in a table of their own, with each method's answer, version and what it shares; a sitting whose row was made from the same file and stored rows (their status, names not printed, figures, places and conflicts included) by the same versions SHALL NOT be computed again, and the rows of a sitting that is no longer read in bulk SHALL be removed. The checks SHALL run with a run over a whole legislature or when named, and SHALL be refused together with a dossier. The command SHALL print their totals apart, and a unit that fails SHALL be named and end the command with an error while the others are stored.

#### Scenario: Agreement
- **WHEN** a sitting's stored votes, the markers and the lists give the same five numbers, each vote marked as often as the reader stored questions, listed in the annex where the reader read a line, and of the same form
- **THEN** the row reads that three program methods agree, with each method's list

#### Scenario: A report without an annex
- **WHEN** a report says "Dit verslag heeft geen bijlage.", marks two votes in the body and prints no list of names
- **THEN** the numbers check agrees on the reader and the markers, the annex method has no answer and says why, and the counts check compares the counts printed at the vote

#### Scenario: The sentence of no annex and an annex all the same
- **WHEN** a report prints "Dit verslag heeft geen bijlage." and a heading of a list after it
- **THEN** the annex is read as any other

#### Scenario: A stored ballot differs from the file
- **WHEN** a stored ballot of a vote is missing
- **THEN** the counts check disagrees and names the vote, with the ballots stored and the names counted in the annex

#### Scenario: A marker printed otherwise
- **WHEN** a vote is carried over to further questions with markers "(Vote/stemming 61)" that the reader does not know
- **THEN** the numbers check disagrees and says, for that vote, how many markers the reader stored and how many the second reading finds

#### Scenario: A heading the reader did not find
- **WHEN** the annex heads an electronic count "Comptage électronique – Elektronische telling: 2" and the reader read no line for vote 2 in the annex
- **THEN** the numbers check disagrees for vote 2

#### Scenario: An annulled vote and a gap
- **WHEN** the annex heads vote 43 "Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)" and no method finds a vote 2
- **THEN** vote 43 is listed as annulled and is no gap, and 2 is named as missing from the series

#### Scenario: A vote stated annulled in the body only
- **WHEN** the body prints "(Stemming nr. 2 is geannuleerd.)" or "(Le vote n° 2 est annulé.)" and the annex has no heading for vote 2
- **THEN** vote 2 is no gap, and the row names it as stated annulled in the body

#### Scenario: An annulled vote the reader stores
- **WHEN** the reader stores vote 2 annulled and the body and the annex state it annulled
- **THEN** the numbers check agrees, and the counts check leaves vote 2 out and names it as not compared; when the reader's stored status is then changed, both rows are computed again and disagree

#### Scenario: A quorum not reached
- **WHEN** the body prints "5 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." after a vote whose annex prints 0, 5 and 0, and the reader stores the status no-quorum with 5 who took part
- **THEN** the counts check agrees, the second reading giving the status no-quorum and 5 who took part

#### Scenario: Counts printed as green lights or not printed at the vote
- **WHEN** an electronic count prints "Er branden 53 groene lichtjes" after its marker and 53 in the annex, and another prints only "Het quorum is niet bereikt." after its marker and 75 in the annex
- **THEN** the first is compared on 53 at the vote and in the annex, the second on the annex alone with the status no-quorum, and the row agrees

#### Scenario: Names not printed
- **WHEN** the annex prints, under a vote's heading, "Wegens technische redenen is het detail van de stemming niet beschikbaar." and the counts without names, and the reader stores the names as not printed
- **THEN** the counts are compared and the ballots are not, and the row agrees

#### Scenario: The body and the annex print different counts
- **WHEN** the body prints 3 yes, 2 no and 0 abstentions for a vote and the annex 3, 0 and 2 with the names under them, and the reader stores both
- **THEN** the counts check is "the sources differ", with the body's counts and total and the annex's counts and names, each read by the reader and the second reading

#### Scenario: Several votes whose sources differ
- **WHEN** in one sitting vote 1 prints different counts in the body and the annex and vote 2 a total of 60 for counts that add up to 6
- **THEN** the row has two printed values, the body and the annex, each naming both votes

#### Scenario: A difference beside a conflict
- **WHEN** a sitting has a vote whose body and annex differ and another whose stored ballots differ from the names printed
- **THEN** the counts check disagrees, names the second vote and mentions the first

#### Scenario: A conflict the second reading does not find
- **WHEN** the reader stores a vote as printed twice differently and both readings give the same figures at the vote and in the annex
- **THEN** the counts check disagrees for that vote

#### Scenario: Only annulled votes
- **WHEN** every vote stored for a sitting is annulled
- **THEN** the counts check is not comparable with the reason class only-annulled

#### Scenario: A number above the ceiling of the series
- **WHEN** a marker prints a number above the ceiling, such as a date joined to it ("(Stemming/vote 20251204)")
- **THEN** that number is named on its own, the row disagrees, and no gap is listed up to it

#### Scenario: The check is independent of the reader
- **WHEN** the source of the second reading is inspected
- **THEN** it imports nothing from the vote reader and contains none of its patterns

### Requirement: The cross-checks are made by an offline, resumable command
The command `cross_check <legislature>` SHALL compute the units of every check, or of the checks and the dossier named, from stored rows and stored copies only, without any request to an official site. Each check's units and verdict rules SHALL be kept in a file of their own with the tolerances of that check and a rules version of their own (`<check>-rules-0.1`; for the checks of the sittings `sittings-rules-0.2`), and the digest of each unit SHALL hold that check's rules version and no version shared by all checks, so that a change to one check's rules computes that check again and no other. A unit whose stored row was made from the same inputs by the same method and rules versions SHALL NOT be computed again; each unit SHALL be stored in a transaction of its own. A run over a whole legislature SHALL remove the rows of units that no longer exist. The command SHALL print, per check, how many units were computed and the stored totals per verdict (the rules check apart, in its own words), with the rows not comparable counted per reason class and the rows whose sources differ, and SHALL end with an error when it could not run (no dossier of the legislature, an unknown dossier or check), when a stored copy it needs cannot be read, when an outcome was refused, or when a unit fails for a reason nobody foresaw; in the last three cases the other units and checks SHALL still be computed and the failed unit named with the error. A check named twice SHALL run once. A dossier that lists several documents of the other house under one number SHALL keep one row for each. A disagreement is a result and no error.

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
- **THEN** its line of totals gives the number of each reason class after the number not comparable, and the number of rows whose sources differ (`the sources differ: N`)
