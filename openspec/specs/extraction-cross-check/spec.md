# extraction-cross-check Specification

## Purpose
Each extraction step answered again by independent program methods, the answers stored side by side with a verdict, and the disagreements listed for a person. Agreement of methods is evidence, not proof.

## Requirements

### Requirement: Each extraction step is answered by more than one program method
The system SHALL answer each of these questions about stored data by the first way (the one whose answer the site shows) and by at least one other program method written without the first way's functions or rules: where a version of a bill's text starts and ends in its document; whether the stored text of a document is what its PDF holds; whether the number and date read from the dossier page are those the document prints; how many paragraphs are unchanged, reworded, removed and added between two versions; which amendments an amendment sheet holds. It SHALL also test what was read from each dossier page against rules the page must satisfy on its own, and SHALL say, beside every such row and in every list and file, that this is one source and no second reading: its results SHALL NOT be worded or counted as agreement of methods. No language model SHALL take part.

#### Scenario: A government bill whose chapter heading is printed three times
- **WHEN** a main document prints the heading of its first chapter in the memorandum, in the preliminary draft and in the bill, and the bill is the last of the three
- **THEN** the run of numbered articles closed by the dating line, the wording shared with the adopted text and the bookmark of the PDF all place the text in the bill, and their answers are stored beside the first way's

#### Scenario: A method that cannot answer
- **WHEN** a method cannot answer (no article 1, no adopted text to align with, no bookmarks, a file the second reader cannot open, a page of the file the second reader cannot load)
- **THEN** it gives no answer and the true reason is stored; it never guesses, and a file that could not be read is never reported as a file that holds nothing

#### Scenario: A rule the page prints no values for
- **WHEN** a dossier page prints no law date, or no status that says adopted in the Chamber
- **THEN** the rule that needs those values is stored as not tested, with what is missing, and is not counted as holding

#### Scenario: A document that only points to another
- **WHEN** a document says its text is that of another document
- **THEN** the other methods are not run for it and the row says there is no first and last paragraph to compare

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

### Requirement: Each method says what it shares with the others
Every stored answer SHALL name the method, its version and the input it has in common with other methods (the stored blocks made by one PDF reader, the stored file, the dating line). The page SHALL state for each check what its methods share and therefore cannot check, and what the comparison leaves out: for the text of a PDF, that the order of the lines and blocks of a page is not compared.

#### Scenario: Methods that read the same blocks
- **WHEN** the first way, the run of articles and the shared wording agree on a document
- **THEN** the row and the page say that all three read the same stored blocks, so a block cut wrongly by the PDF reader would mislead all three

### Requirement: The cross-checks are made by an offline, resumable command
The command `cross_check <legislature>` SHALL compute the units of every check, or of the checks and the dossier named, from stored rows and stored copies only, without any request to an official site. Each check's units and verdict rules SHALL be kept in a file of their own with the tolerances of that check and a rules version of their own (`<check>-rules-0.1`; for the checks of the sittings `sittings-rules-0.3`), and the digest of each unit SHALL hold that check's rules version and no version shared by all checks, so that a change to one check's rules computes that check again and no other. A unit whose stored row was made from the same inputs by the same method and rules versions SHALL NOT be computed again; each unit SHALL be stored in a transaction of its own. A run over a whole legislature SHALL remove the rows of units that no longer exist. The command SHALL print, per check, how many units were computed and the stored totals per verdict (the rules check apart, in its own words), with the rows not comparable counted per reason class and the rows whose sources differ, and SHALL end with an error when it could not run (no dossier of the legislature, an unknown dossier or check), when a stored copy it needs cannot be read, when an outcome was refused, or when a unit fails for a reason nobody foresaw; in the last three cases the other units and checks SHALL still be computed and the failed unit named with the error. A check named twice SHALL run once. A dossier that lists several documents of the other house under one number SHALL keep one row for each. A disagreement is a result and no error.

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

### Requirement: A page lists the checks with disagreements first
The page `/checks/<legislature>/` SHALL show, per check, how many units have each verdict, the rows whose sources differ among them, each count opening its rows, and by default the disagreements of the start-and-end check with the largest difference first. The rules check SHALL be counted in a table of its own, headed as one source and no second method, with its own verdicts, and each of its rows SHALL carry that statement beside it in every view. Each row SHALL show the methods' answers side by side with their versions, the reason where a method gave none, and links to the dossier, the document's text on the site, the comparison and the official PDF or dossier page. A row whose sources differ SHALL show each printed value with its source, its place and the readings that give it; a row that is not comparable SHALL say its reason class in words. The page SHALL say what agreement is and is not, what "the sources differ" means and that nothing is corrected by it, which reason classes each check states (the checks of the sittings too) and how many rows each class has, what each check's methods share, when the rows were made, and that a text stored since then is not checked until the command runs again. Unknown parameters, checks or verdicts SHALL be refused; an unknown dossier or legislature is "not found".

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

### Requirement: The votes read in bulk are answered a second way per sitting
For every sitting read in bulk the command `cross_check <legislature>` SHALL answer two questions by the reader's stored rows and by a second program method written without the reader's functions, patterns or lists of labels, which reads the stored file as plain text, builds no paragraphs and compares each line in a normal form of its own (no spaces, accents folded, lower case), knowing a marker as a bracketed line of two label words in either order with a number and a heading of the annex as two label words joined by any dash in either order, ":" and a number, with a status in brackets. The first question is which votes the report numbers: the stored votes, the distinct markers in the body together with the votes a bracketed sentence of the body states annulled, and the headings of the lists in the annex; and for each vote how often the body marks it and how many of those markers carry an earlier result over, whether the annex heads it, its form where the body or the annex states one, whether it is annulled as the reader stores it and as the body or the annex states it, and the numbers from 1 to the highest without a gap, an annulled vote printed in the annex or stated annulled by the body being no gap, the series being checked up to a fixed ceiling above any sitting's number of votes and a number above that ceiling being named on its own and making the row disagree, never filled with gaps; a sign of a vote held that no marker numbers SHALL be listed and SHALL make the row disagree. A report that says it has no annex and in which neither a heading of a list nor the title of an annex stands SHALL leave the method of the annex without an answer, with that reason, and the other two methods SHALL be compared. The second question is, for every stored vote, what each place of the report prints: the reader's stored counts at the vote, the total printed with them, the members who took part, the counts printed in the annex and the stored ballots counted per answer, each against the second reading of the same place, which reads the counts and the total after a marker, the sentence or the green lights of an electronic count, in the lines right after the vote the members who took part and the statement that the quorum was not reached, in the annex the counts (after the sentence that the detail of the vote is not available, where one is printed) and the names counted, and the status the reader stores against the status the second reading finds. A value one reading gives and the other does not SHALL be a difference. An annulled vote SHALL NOT be compared on figures; the ballots of a vote whose names the reader stores as not printed SHALL NOT be compared, and the second reading SHALL then not count as many names as the annex prints counts; a vote not read SHALL be compared only on what the reader stored for it (the status "quorum not reached", which the reader stores only for a vote it read, aside), a difference there making the row disagree, and SHALL NOT be counted as a vote compared nor compared body against annex; the summary SHALL name it. The members who took part SHALL be the reader's only where the stored row states them (a conflict that prints them, or the stored total of a vote without quorum whose body prints no counts); after a block of counts the stored total does not say whether a sentence printed them, and a figure of the second reading SHALL then be compared with that total. Where the two readings agree on every place, the body and the annex SHALL be compared: the counts at the vote against the counts in the annex, the printed total against the sum of the counts, the members who took part against the total; the differences so found SHALL be those the reader stores as printed twice differently (document numbers aside), or the row disagrees. A sitting with any difference between the readings SHALL disagree; a sitting whose only differences are between the body and the annex SHALL have the verdict "the sources differ", with two printed values, the body (its counts and printed total) and the annex (its counts and the number of names), each naming the votes, their places and both readings, and the votes and what differs SHALL be listed with the row. There SHALL be no tolerance. A sitting without a stored vote, one all of whose votes are not read (unless a figure the reader kept for one of them differs from the second reading: then it disagrees), and one all of whose votes are annulled SHALL be stored as not comparable for the counts, each with its reason class. The rows SHALL be stored per sitting in a table of their own, with each method's answer, version and what it shares; a sitting whose row was made from the same file and stored rows (their status, names not printed, figures, places and conflicts included) by the same versions SHALL NOT be computed again, and the rows of a sitting that is no longer read in bulk SHALL be removed. The checks SHALL run with a run over a whole legislature or when named, and SHALL be refused together with a dossier. The command SHALL print their totals apart, and a unit that fails SHALL be named and end the command with an error while the others are stored.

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

#### Scenario: A quorum not reached after a block of counts
- **WHEN** one vote prints a block of counts with a total of 6 and then only "Het quorum is niet bereikt.", another the same block and "6 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt.", and the reader stores both alike (no-quorum, total 6, no conflict)
- **THEN** the counts check agrees, no figure of members who took part being made up for the reader; when the stored total of the second is then 7, the row disagrees

#### Scenario: A vote not read with figures kept
- **WHEN** the only vote of a sitting is stored as not read with the counts at the vote that the second reading also finds, and the annex prints other counts
- **THEN** the counts check is not comparable with the reason class no-vote-read; beside a vote read that agrees, the row agrees, counts one vote compared and names the vote not read as compared in part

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

### Requirement: The sitting checks are shown as agreement of program methods
The page of a sitting SHALL show its two rows with the wording "program methods agree", "the program methods disagree" or "the sources differ" (with each printed value, its source and place), each method and what the methods share, and the statement that agreement is evidence and not proof and that no person has looked. The page of checks of a legislature SHALL count the sitting checks in a table of their own, with the rows whose sources differ and the rows not comparable per reason class, list the reason classes of each sitting check, and link to the sittings. The words of a reason class SHALL say what the code knows, not what the report prints: a sitting for which the vote reader stored no vote is not thereby a report that numbers no vote. Neither SHALL use the word "verified".

#### Scenario: Sitting page
- **WHEN** the checks of a sitting are stored
- **THEN** its page shows both questions with the verdict in those words and the methods

#### Scenario: The reason classes of the sitting checks
- **WHEN** a sitting check has rows that are not comparable
- **THEN** the page of checks of the legislature gives the number of rows of each reason class with its words, and lists every reason class of each sitting check

#### Scenario: A sitting whose sources differ
- **WHEN** the counts check of a sitting has the verdict "the sources differ"
- **THEN** its page says that the sources differ and shows the counts of the body and of the annex with their places

### Requirement: The parts of a government bill's main document are answered by its bookmarks
The cross-check SHALL compare, for every main document of a government bill read for its parts, the pages on which the headings reader puts the preliminary draft, the opinion of the Council of State and the bill with the pages the PDF's bookmarks name for them (AVP, RVS, PRJ), as a check of its own ("document-parts"). They agree when both give the same pages for each of the three parts; there is no tolerance. A heading that numbers the next part of its kind (a number one higher than that of the heading of that kind before it, which counts as 1 without a number) and stands behind a bookmark of that kind, before the bookmark that opens any other file, SHALL be no difference, because a bookmark opens a file and a file can print two parts; the row SHALL name its page. A PDF without bookmarks, or whose bookmarks name none of the three, SHALL be not comparable with the reason. The check SHALL say that it tells nothing about the commentary on the articles or about committee reports.

#### Scenario: Agreement
- **WHEN** the headings and the bookmarks put the draft on page 5, the opinion on page 6 and the bill on page 7
- **THEN** the row says the methods agree

#### Scenario: A bookmark on another page
- **WHEN** the bookmark of the opinion stands on page 5 and its heading on page 6
- **THEN** the row is a disagreement that names the opinion

#### Scenario: Two drafts in one file
- **WHEN** the bookmark of the draft stands on page 23, that of the opinion on page 74, and headings print "VOORONTWERP VAN WET (1)" on page 23 and "(2)" on page 35 (56K1379001)
- **THEN** the row says the methods agree and names the further draft on page 35

#### Scenario: A numbered heading in another file
- **WHEN** the file of the impact analysis starts on page 60 and a heading "VOORONTWERP VAN WET (2)" stands on page 65
- **THEN** the row is a disagreement

#### Scenario: A number printed twice
- **WHEN** headings print "(1)", "(2)" and again "(2)" in one file
- **THEN** the first "(2)" is named as a further part and the second is a disagreement

#### Scenario: A second heading without a number
- **WHEN** a second heading of the bill without a number stands on a page no bookmark names
- **THEN** the row is a disagreement

### Requirement: Who put a sheet forward is answered a second way
`cross_check` SHALL compare, for every amendment sheet whose amendments are stored, the persons the sheet's signature lines were joined to by `match_names` with the authors the dossier page lists for that sheet as a document: by the member key on the line, and only for a line without a key by the same rules of the person lookup; the line of the government SHALL count as the government. The methods SHALL agree when both name the same persons and both or neither name the government, with no tolerance. A side SHALL give no answer when one of its names could not be joined to exactly one person or when it has no line; the sheet SHALL NOT be compared when the dossier page lists persons no signature line names while the names under an amendment of the sheet could not be read; an amendment that was read and prints no name SHALL leave no hole. A signature line without a stored outcome SHALL keep its side from answering. The check SHALL say what the methods share (the roster, and the rules for a page line without a key) and SHALL be shown as agreement of program methods, never as verified.

#### Scenario: Agreement
- **WHEN** the signature lines name Cor Van Tester and Dan Sample and the dossier page lists the same two
- **THEN** the row says that both name the same 2 persons

#### Scenario: Government
- **WHEN** a sheet is signed "De minister van Justitie, Dan Sample" and the page lists "Gouvernement/Regering"
- **THEN** both name no member and the government, and the methods agree

#### Scenario: Missing signatures
- **WHEN** the page lists two members, the signatures name one, and one amendment of the sheet could not be read
- **THEN** the sheet is not compared, and the row says why

### Requirement: The date a document prints is compared with the dossier page as a fact of its own
The check of a document's number and date SHALL compare the number the dossier page gives with the number printed in the header of the document's first page and in the file's properties, and SHALL compare the date printed on the first page, once in Dutch and once in French, with the dates the dossier page prints for the document as a different fact: the cover prints the document's own date, the dossier page its filing date and its distribution date. The cover date SHALL match when it lies from 21 days before the filing date up to the later of the filing date and the distribution date (the filing date when no distribution date is printed), but at most 90 days after the filing date; the row then agrees and its detail SHALL name which date the cover matches (the filing date, the distribution date, between the two, or how many days before filing). A cover marked "TER VERVANGING VAN HET VROEGER RONDGEDEELDE STUK" or "EN REMPLACEMENT DU DOCUMENT DISTRIBUÉ PRÉCÉDEMMENT" SHALL be compared with the latest date the page prints for the document, with no limit after the filing date, and the row SHALL say that it is a replacement; it SHALL say that the replacement was compared beyond the limit only where its date lies more than 90 days after filing. A cover date outside the window SHALL be "the sources differ" only when the Dutch and the French cover print the same date and a plain text search of the stored dossier page, written without the page's parser, finds the page's dates in the document's own part of the page; `detail.printed` SHALL then hold the dossier page's dates and the cover's date, each with its place and its two readings, and nothing SHALL be corrected. Otherwise the row SHALL disagree, as SHALL any difference in the number.

#### Scenario: A cover dated on the day of distribution
- **WHEN** the page prints filing 2024-10-09 and distribution 2024-10-10 and the cover prints 10 oktober 2024 and 10 octobre 2024
- **THEN** the row agrees and its detail says that the cover prints the distribution date

#### Scenario: A cover dated before filing
- **WHEN** the cover prints a date 18 days before the filing date
- **THEN** the row agrees and its detail says 18 days before the filing date; at 22 days before, outside the window, the sources differ

#### Scenario: A year mistyped on the dossier page
- **WHEN** the page prints filing 2028-12-18 and distribution 2025-12-19, the cover 18 december 2025 in both languages, and the text search of the stored page finds both dates in the document's part
- **THEN** the row is "the sources differ" with the page's dates and the cover's date, and nothing is corrected

#### Scenario: A filing date mistyped years before a cover dated on the distribution date
- **WHEN** the page prints filing 2023-03-26 and distribution 2026-03-26, the cover 26 maart 2026 and 26 mars 2026, and the text search finds both page dates
- **THEN** the cover lies more than 90 days after filing, outside the window, and the row is "the sources differ"

#### Scenario: A replacement dated more than 90 days after filing
- **WHEN** a cover marked as a replacement prints the distribution date, 102 days after filing
- **THEN** the row agrees and says the replacement may be dated up to the latest page date; the same cover without the mark is "the sources differ"

#### Scenario: A replacement dated on its filing date
- **WHEN** a cover marked as a replacement prints the filing date
- **THEN** the row agrees, says that the cover marks itself as a replacement, and does not say it was compared with another date

#### Scenario: The second reading of the page does not confirm it
- **WHEN** the cover date lies outside the window and the text search does not find the stored filing date in the document's part of the page
- **THEN** the row disagrees

#### Scenario: The two languages of the cover differ
- **WHEN** the cover date lies outside the window and the Dutch and French dates are not the same, or only one is read
- **THEN** the row disagrees, not "the sources differ"

### Requirement: The second reading of a PDF gives the painted letters once
The second reader of a PDF (PDFium) SHALL give, for each page, only the letters PDFium's own data shows to be painted,
each once: a letter in text render mode 3, a letter whose box centre lies outside the page's crop box, and a letter
that is not seen SHALL be left out, each counted by its reason. A letter is seen when the page, drawn without its text
object and the repeats of it, changes over at least half the height and half the width of its box; an image painted over it does not hide it. Of letters of the same character
whose boxes overlap by at least 80 % of the smaller one, only the first drawn SHALL be kept, the letters PDFium gives
for one glyph (a ligature) never counting as copies of each other. A
glyph PDFium marks as having no Unicode value SHALL NOT be given as a letter. PDFium's right-to-left handling loses
that mark, so a character without it whose bidirectional class is right to left (R or AL) SHALL NOT be
given as a letter either when PDFium gives no Unicode value for some other glyph of a font of the same name in the
file. Known limits: the neutral glyph numbers of the same run lose the mark as well, and one that PDFium writes as a
letter, a modifier letter or figures is still given, since nothing tells it from a real letter of such a font (it can
only count a letter too many, towards a disagreement). PDFium's
mark of a hyphen at a line end
(U+0002) SHALL end the line. No rule of the first way's reader SHALL be imported or copied.

#### Scenario: A clipped passage of a pasted annex
- **WHEN** a page holds black letters in render mode 0 that lie outside the clipping path in force, in the page or in a form XObject
- **THEN** the second reading leaves them out as not painted, and the letters of the page that are shown are kept

#### Scenario: White letters
- **WHEN** a page holds white letters on the white page and white letters on a dark filled shape
- **THEN** the second reading leaves out the first and keeps the second

#### Scenario: A page drawn twice on the same spot
- **WHEN** the same letters are drawn again over the letters already drawn
- **THEN** the second reading gives them once, and counts the copies

#### Scenario: A ligature
- **WHEN** a word holds a glyph PDFium gives as two letters with the same box ("ff")
- **THEN** both letters are kept and no spot of overlapping letters is found

#### Scenario: A hyphen at a line end
- **WHEN** PDFium writes U+0002 for a hyphen at a line end with no line end after it, and an amendment heading follows on the next line
- **THEN** the heading counter finds the heading at the start of a line

#### Scenario: A glyph number that falls on a right-to-left letter
- **WHEN** a font without a character map shows glyph 1658, which PDFium gives as an Arabic letter without its mark, beside glyphs PDFium marks
- **THEN** the second reading does not give it as a letter, and counts it among the glyphs without a letter or in the not-text area it lies in

#### Scenario: A right-to-left letter of a font that gives its letters
- **WHEN** every character PDFium gives of a font has a Unicode value
- **THEN** its right-to-left letters are kept

#### Scenario: Two footers in one place
- **WHEN** a footer lies under a white box and another footer with some of the same letters is drawn on the box
- **THEN** the second reading gives the letters of the footer that is seen, also those PDFium names the hidden one for

#### Scenario: A descender under the edge of a cover
- **WHEN** a cover hides a letter but for the end of its descender
- **THEN** the letter is left out as not painted

### Requirement: pdf-text leaves coded passages and overlapping layers apart, with no share tolerance
The check "pdf-text" SHALL leave out of both counts the area of every stored block of kind `not-text` (a passage whose
font gives no letters, with its area in the coordinates of every stored block: points, x from the left and top from
the top of the page as the first way gives it, turned by /Rotate), whatever the block's margin flag and language, never
counting its reason as stored text, and the font codes "(cid:N)" of texts stored by earlier readers, and
SHALL leave out of the second reading the glyphs PDFium marks as having no Unicode value. Letters and digits PDFium
reads with a Unicode value inside a `not-text` area SHALL count as letters only the second reading gives, except those
the stored text holds at that place: of a letter of which the stored text of the page holds more than the second reading
gives outside the areas, one in an area for each one more, where a stored block whose box meets the letter's box holds
that letter (both readers have it: a letter can stand over the box of a glyph without letters). A page with a letter
counted as only one reading's, in an area or outside, SHALL be counted among the differing pages, of which the row
names the ten that differ most, each with its counts. A page with
such a passage (a stored line with font codes or with the mark U+FFFD of missing letters, a glyph without a letter in the
second reading, or a `not-text` area) is a coded page. The areas that are page headers or footers (the block's margin
flag) SHALL be counted apart. A row with
coded pages and no letter left to compare on any page SHALL be not comparable, reason class `coded-font`; otherwise
the rest SHALL be compared and the coded pages named: the row's detail SHALL list every coded page and its summary
SHALL give their number, the first 20 of them and how many more there are. Letters and digits are compared on every
page; lines are looked for as runs only in the body after the first two pages, and only a line (or a cell of a table
row) of 8 letters or digits or more. The first two pages, headers and footers are compared on their characters only.
A stored body line that is looked for, that does not stand as one run and whose
share of its block's height (each printed line of a block, from the top, an equal share) meets a spot where PDFium's
boxes of different letters overlap by at least a tenth of the smaller box SHALL be counted apart, as layered; a pair
of letters of which one does not read across the page as stored (its baseline, turned by /Rotate, more than 1 degree
off the page's width) SHALL mark no spot and SHALL be counted;
a row whose only differences are layered lines SHALL be not comparable, reason class `overlapping-layers`. A letter and
the two glyphs just before it in PDFium's order SHALL NOT mark a spot. Each cell of a stored table row (cells held apart by a
tab) SHALL be looked up as its own run. The share of
characters and of lines that may differ within the tolerance SHALL be 0 until a residual with a named, measured cause is
set.

#### Scenario: A coded annex beside ordinary text
- **WHEN** some pages of a document are in a font that gives no letters and the stored text marks their area as not-text, and the other pages read the same in both readings
- **THEN** the row agrees, its detail lists the coded pages and the letters left out, and its summary names those pages

#### Scenario: More than 20 coded pages
- **WHEN** a document has 22 pages with a font that gives no letters
- **THEN** its detail lists all 22 and its summary names the first 20 and says that there are 2 more

#### Scenario: Readable letters in an area marked as not text
- **WHEN** PDFium reads letters with a Unicode value inside the area of a stored block of kind `not-text` that no stored block at their place holds
- **THEN** the row disagrees, its summary says how many such letters the second reading reads there, and each such page is counted as differing, those among the ten that differ most named with their count

#### Scenario: A lost letter and an extra letter at different places
- **WHEN** the stored text holds a letter PDFium does not give, and PDFium reads the same letter inside a not-text area elsewhere on the page
- **THEN** both are counted: they do not answer for each other

#### Scenario: A turned page
- **WHEN** a page is turned by /Rotate or its MediaBox does not start at 0 0
- **THEN** the spots of overlapping letters and the `not-text` areas are placed where the stored blocks place the same letters

#### Scenario: Every page coded
- **WHEN** every page with text is in a font that gives no letters
- **THEN** the row is not comparable with the reason class `coded-font`

#### Scenario: Two layers of text
- **WHEN** two texts are drawn over each other and the stored lines there do not stand as runs in the second reading, and nothing else differs
- **THEN** the row is not comparable with the reason class `overlapping-layers`

#### Scenario: A spot on one line of a long block
- **WHEN** a stored block holds a line over two texts drawn over each other and, far above it in the same block, a line that does not stand as one run
- **THEN** the first line is counted as layered and the other apart, and the row disagrees

#### Scenario: Two texts drawn over each other in text set sideways
- **WHEN** a block of text set sideways holds a line over two texts drawn over each other and a line beside it that does not stand as one run
- **THEN** no spot is given for those letters, they are counted, and both lines are counted apart

#### Scenario: A page number drawn half over the footer
- **WHEN** the page number is drawn a little below the last word of the footer, so that their boxes overlap but no centre lies in the other's box
- **THEN** a spot of overlapping letters is found there

#### Scenario: A kerned pair
- **WHEN** an italic "ij" is set so tight that the j reaches over the i
- **THEN** no spot of overlapping letters is found

#### Scenario: A table row
- **WHEN** a stored table row holds its cells apart by a tab and the second reading gives the cells in another order
- **THEN** every cell of 8 letters or more stands as its own run and the row is not counted apart

#### Scenario: One line of two columns
- **WHEN** one stored body line after the first two pages, of 8 letters or digits or more, does not stand as one run and nothing explains it
- **THEN** the row disagrees: there is no share tolerance

#### Scenario: A line with letters missing
- **WHEN** a stored line holds U+FFFD where its font gives no letters and the rest of the line reads the same in both readings
- **THEN** the row agrees and counts the line among those with glyphs that have no letter

#### Scenario: A letter standing over a glyph without letters
- **WHEN** a readable digit of the footer has its centre in the area of the raised glyph beside it, and the stored text holds it
- **THEN** the row agrees

#### Scenario: A page footer in a font that gives no letters
- **WHEN** a not-text block has the margin flag
- **THEN** its area is left out as any other, and the detail counts it apart as a header or footer

### Requirement: pdf-text confirms a second copy with the second reader
Where the stored text leaves out a second copy, the pdf-text check SHALL read the file with PDFium, compare PDFium's words of the second half with those of the first page against page in their order, and test that both halves are the same text (the same letters, figures and numbers, the same order on a page that holds its counterpart's letters and figures, and no page with numbers both added and missing), by code of its own, leave the not-text areas of the first copy out of both, and compare the stored text with the first copy only. When PDFium's page count is not twice the pages stored, or less than 0.95 of the words match, or a page matches less than half, or the halves are not the same text, the row SHALL be a disagreement that says so.

#### Scenario: Confirmed
- **WHEN** the stored text holds the first 3 of 6 pages and PDFium reads pages 4 to 6 as pages 1 to 3
- **THEN** only pages 1 to 3 are compared and the summary names the second copy

#### Scenario: Not confirmed
- **WHEN** the record names a second copy and PDFium reads other text on those pages
- **THEN** the row is a disagreement

### Requirement: The readings of the file see the first copy only
The bookmarks read for version-bounds and document-parts SHALL leave out the second copy of a file whose stored text names one. The heading count of an amendment sheet SHALL leave it out only when its own reading finds the same headings, in each language, in both halves; otherwise it SHALL count the headings of the whole file and say so.

#### Scenario: Bookmarks of both copies
- **WHEN** both copies bookmark their bill
- **THEN** only the bill of the first copy is named, and it ends where the first copy ends at the latest

#### Scenario: A second copy named over another amendment
- **WHEN** the record names a second copy of a sheet and the pages from there hold another amendment heading
- **THEN** both halves are counted and the amendment-numbers row is a disagreement

### Requirement: The headings of an amendment sheet are counted by rules of their own
The check of the amendment numbers SHALL count, in the text of the second reading, the lines that begin with a capital N, a number and somebody who tables an amendment (a title, the government or a name, with or without "van" or "de"), by rules written apart from the amendment reader's, and SHALL leave out signs without a width and the sign that the second reading writes for a glyph that draws nothing (U+FFFC). A line that is no heading without that sign SHALL be tried with a space in its place. Each heading SHALL count for the language of its words, whatever form its "N" has.

#### Scenario: A sign without a width before the preposition
- **WHEN** a line reads "N° 86", a hair space, a sign without a width, "de M. Tester"
- **THEN** it is the French heading of amendment 86

#### Scenario: A glyph that draws nothing inside a heading
- **WHEN** the second reading gives "Nr. 12", U+FFFC, " van de regering"
- **THEN** it is the Dutch heading of amendment 12, shown without that sign

#### Scenario: A glyph that draws nothing in the place of a space
- **WHEN** the second reading gives "Nr. 7 van mevrouw", U+FFFC, "Tester"
- **THEN** it is the Dutch heading of amendment 7

### Requirement: A reference is no heading of an amendment
The check SHALL NOT count a line that begins in lower case, or whose number is followed by a date.

#### Scenario: A reference at the start of a line
- **WHEN** a line reads "n° 10 du Service juridique de la Chambre."
- **THEN** it is not counted

### Requirement: A misprinted heading is named, not counted as a missing amendment
When a page holds two headings with one number in one language the sheet no other heading with that number, and the amendment reader a heading of it in each column, the check SHALL count the second for the other language and SHALL say in the row which heading is printed in one language in both columns.

#### Scenario: One language in both columns
- **WHEN** a page prints "N° 99 de M. Tester" in both columns and the reader has amendment 99
- **THEN** the row agrees and names amendment 99 as printed in French in both columns

#### Scenario: One heading twice in one column
- **WHEN** the French column prints "N° 5" twice and no Dutch heading 5 is found
- **THEN** the row is a disagreement

### Requirement: Two columns with different numbers over one amendment are sources that differ
When the amendment reader refused an amendment because the heading beside its own prints another number, the second reading finds the same two headings on one page, and nothing else keeps the three lists apart, the row SHALL be "the sources differ" with the number, place and readings of each column. In every other case lists that are not the same SHALL be a disagreement.

#### Scenario: Two numbers exchanged
- **WHEN** "Nr. 1" stands beside "N° 2" and "Nr. 2" beside "N° 1"
- **THEN** the row is "the sources differ" with both pairs, not an agreement

#### Scenario: Two numbers over one amendment
- **WHEN** the Dutch column prints "Nr. 48" beside "N° 47" in the French one, the reader refused amendment 48 for it, and amendment 47 stands on the page before
- **THEN** the row is "the sources differ", with 48 for the Dutch column and 47 for the French column

#### Scenario: Two numbers over one amendment and another one missing
- **WHEN** the same sheet also holds a Dutch heading for which no French one is found
- **THEN** the row is a disagreement

### Requirement: Names the sheet and the dossier page print differently
When the signature lines and the author lines of a sheet name different persons, the row SHALL be "the sources differ" only when a second search confirms every difference: of all stored blocks of the sheet, whatever part of an amendment they were read as, and of the stored dossier page, without the amendment reader and without the parser of the page. `detail.printed` SHALL hold what each prints, with its place and its two readings. Otherwise the row SHALL disagree or stay not compared.

#### Scenario: An author who signs nothing
- **WHEN** the page lists Dan Mocker, no signature line names him, and his name stands on no line of its own in the sheet
- **THEN** the sources differ

#### Scenario: A signature the reader missed
- **WHEN** the page lists Dan Mocker and "Dan Mocker (B)" stands in a block that no signature was read from
- **THEN** the row is a disagreement

### Requirement: Nobody is said not to sign on a doubtful line
The row SHALL NOT say that a listed author signs no amendment when the sheet prints, on a line of its own, that name with a few letters changed, with the family name first, with an initial or behind a title, or when a signature line taken for no name holds a word of it. A sheet where the names under an amendment could not be read SHALL NOT agree while a person whom neither side names stands in it as a signature does. A name that both sources print alike SHALL be no difference between them.

#### Scenario: The family name first
- **WHEN** the page lists Dan Mocker, no signature was read for him, and the sheet prints "Mocker Dan (B)" on a line of its own
- **THEN** the row is a disagreement, not "the sources differ"

#### Scenario: A name under an amendment that was not read
- **WHEN** both sides name Bea Sample, one amendment was not read, and "Dan Mocker (B)" stands on a line of the sheet
- **THEN** the sheet is not compared, and the row names Dan Mocker

### Requirement: A printed name nobody in the register has
A name that no person of the register has SHALL be joined to nobody. The row SHALL show it as printed, beside the one person whose name comes nearest: at most three letters apart and at most one letter in five, or one the beginning of the other. When no name comes near, or two come equally near, the sources SHALL differ only when each side then has exactly one name too many.

#### Scenario: A misspelt signature
- **WHEN** a sheet is signed "Bea Sampel" and the page lists "Bea, Sample"
- **THEN** the sources differ, and no signature is joined to Bea Sample

#### Scenario: A misprinted author
- **WHEN** the page lists "Alfred, Mocker", nobody has that name, and the sheet signs one person the page does not list
- **THEN** the sources differ, and both names are shown

### Requirement: Both printed headings of a misprinted one
When a sheet prints the heading of an amendment in one language in both columns, the row of the amendment numbers SHALL hold both headings as printed in its detail and name them in its summary.

#### Scenario: A French heading over the Dutch column
- **WHEN** both columns print "N° 99 de M. Tester"
- **THEN** the summary and the detail hold both lines, with the number and the page

### Requirement: Shared wording stops at what is printed around a text
For version-bounds, the run of wording a document shares with another document of its dossier SHALL NOT cross a block that the Chamber prints around a text: the address of a resolution, a heading that holds only the type of the document, the list of the dossier's documents ("Zie:"), a dating line with its place, the King's name, or the signatures.

#### Scenario: The same annex in both documents
- **WHEN** a bill and the adopted text print the same tables, in the bill behind the dating line and the signatures
- **THEN** the shared wording ends at the last paragraph before the dating line

#### Scenario: The address of a resolution
- **WHEN** both documents print "De Kamer van volksvertegenwoordigers," above the first recital
- **THEN** the shared wording starts at the first recital

### Requirement: A date or a name alone is no edge of a text
A date alone in its block SHALL count as printed around a text only beside another date or above a signature, and one name with a party only below a date.

#### Scenario: A date in a table
- **WHEN** a paragraph of the text holds only "2 september 2024" and no date or name stands beside it
- **THEN** the run goes on past it

### Requirement: What the comparison of words leaves out
For the shared wording of version-bounds, the words SHALL be compared without the hyphens between letters. The cover SHALL be left out, and the second page only when it holds the list of abbreviations. One shared paragraph SHALL be no answer.

#### Scenario: A word cut at a line end
- **WHEN** one document prints "parlemen-taire" and the other "parlementaire"
- **THEN** the two are the same word

#### Scenario: A short text on the second page
- **WHEN** an adopted text begins on its second page, which holds no list of abbreviations
- **THEN** the shared wording is read from that page on

### Requirement: Of several parts with the articles, the bill is the one held best
When more than one part between such blocks holds the heading of an article 1 and text in both languages, the shared wording SHALL be read in the part of whose words the other document holds the largest share, what stands before that heading (the King's preamble) left out. A part that the other document prints behind an earlier one SHALL NOT be taken for the bill, unless the earlier one is held less than half as well.

#### Scenario: Draft and bill in one file
- **WHEN** a file prints the preliminary draft with the opinion on it, and then the bill
- **THEN** the shared wording is read in the bill

#### Scenario: A treaty behind the bill
- **WHEN** both documents print, behind the articles of the bill, a treaty with articles of its own, and only the bill was amended
- **THEN** the shared wording is read in the bill

#### Scenario: A memorandum that quotes article 1
- **WHEN** the memorandum prints article 1 word for word and comments on the others, and the bill follows
- **THEN** the shared wording is read in the bill

### Requirement: Shared wording answers with a range at an amended edge
Where the run of shared wording ends in words the other document does not hold, the method SHALL answer with a range of last paragraphs, from its last shared sentence to the next block printed around a text. Where nothing follows the run before the edge, there is no range.

#### Scenario: The last article was amended
- **WHEN** the adopted text gives the last article other words than the bill
- **THEN** the shared wording ends anywhere from the last shared sentence to the paragraph above the dating line

### Requirement: A range at the start reaches back to the printed edge
At the start the range SHALL reach back to the first run of shared wording in the same part, and above that over everything the other document does not hold, up to the block printed around the text; a long paragraph the other document holds stops it.

#### Scenario: Long amended articles in the middle
- **WHEN** the first and the last articles are shared and long articles between them were rewritten
- **THEN** the text may start as early as the first of them

### Requirement: A range confirms nothing
A paragraph inside a range SHALL NOT be counted as confirmed by the shared wording, also when the run of shared words stops at that very paragraph: the row SHALL give the number of paragraphs left open (`detail.unconfirmed_blocks`), and neither the row nor a dossier page SHALL count that method among those that agree. When the shared wording is the only other method that gives paragraphs and leaves an edge open, the row SHALL be not comparable with the reason `amended-edge`.

#### Scenario: Two methods and a range
- **WHEN** the first way and the run of articles give the same paragraphs and the range allows them
- **THEN** the row says that two methods agree and that the shared wording cannot say where the text ends

#### Scenario: Only a range
- **WHEN** a resolution has no articles and its last request was rewritten
- **THEN** the row is not comparable, with the reason `amended-edge`

### Requirement: A range contradicts what lies outside it
A paragraph outside the range SHALL be a difference. A row SHALL name one method as the only one that differs only when two others give the paragraphs, a range not counting as one of the two. A bookmark SHALL be compared with the range, not with the run.

#### Scenario: A version cut short
- **WHEN** the stored version ends inside wording that both documents hold
- **THEN** the row is a disagreement

### Requirement: A main document is compared with every adopted text
For version-bounds the wording of a main document SHALL be compared with that of all adopted texts of the dossier that print a text of their own.

#### Scenario: A first adopted text with part of the articles
- **WHEN** two adopted texts each print a part of the bill's articles
- **THEN** the shared wording covers both parts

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

### Requirement: An annex behind an adopted text is no part of it
The run of articles and the shared wording SHALL read an adopted text only up to its annex, and their answers SHALL name the paragraph the annex starts at. An annex SHALL open a page, not in the middle of a sentence, and stand behind the last article of the text's own numbering.

#### Scenario: A new last article that resembles the annex
- **WHEN** a new article 4 opens a page with a sentence that a treaty behind the bill prints almost alike
- **THEN** it is the text's last article and no annex

### Requirement: How an annex is recognised
An annex SHALL start at the first page that opens with the heading of an annex, or from which on the text prints what the main document prints behind the closing line of the bill and not in the bill, for at least a quarter of its words. Where the main document is not stored that wording SHALL not count. Behind the last article, 1,000 words or more of which at least 16% are figures SHALL be tables, and the annex SHALL start at the first page they open.

#### Scenario: Tables behind the articles
- **WHEN** an adopted text prints, from the top of a page, tables that the main document prints behind the King's signature
- **THEN** the run of articles and the shared wording end before that page

#### Scenario: A regulation annexed to a proposal
- **WHEN** a page opens with "BIJLAGE" behind the last article and holds a new article 1
- **THEN** the text ends before that page

#### Scenario: A replaced annex inside an article
- **WHEN** a page opens with "Bijlage 1 bij dezelfde wet wordt vervangen als volgt:"
- **THEN** it opens no annex

#### Scenario: Tables of a budget whose bill cannot be read
- **WHEN** an adopted budget prints pages of amounts behind its last article under a title that no rule knows
- **THEN** the text ends before the first of those pages

### Requirement: The King closes the bill
Of several closed runs of articles in a document, those under the heading of an annex SHALL be left out, and the bill SHALL be the last one closed by the King's line ("Gegeven te", "Donné à"), alone or run into the last article; where he closes none, the last closed one before an explanatory text that opens behind a closed run.

#### Scenario: A law that approves a treaty
- **WHEN** a bill of two articles closed by "Gegeven te Brussel" is followed by a treaty closed by "Gedaan te Brussel, 19 oktober 2018"
- **THEN** the run is that of the bill

#### Scenario: A regulation annexed with its own explanatory text
- **WHEN** a signed proposal is followed by "TOELICHTING", a new regulation with articles from 1 on, and signatures
- **THEN** the run is the articles of the first proposal

### Requirement: A file with several numbered bills
Where a file holds several numbered bills behind its cover ("WETSONTWERP (I)", "WETSONTWERP (II)"), the run of articles and the bookmarks SHALL give no answer and say why.

#### Scenario: Two dossiers print one file
- **WHEN** documents 1619/001 and 1620/001 are the same file with bills I and II
- **THEN** each is compared by the shared wording only

### Requirement: The reasons why a text cannot be compared are told apart
A document that points to another text SHALL have the reason `ambiguous-pointer` when it does not name exactly one document, `partial-pointer` when it holds only some articles and prints none, `target-has-no-text` when no version is stored of the document it names. A document of a kind in which the first way knows no heading SHALL have `no-text-heading`. A text without any numbered article that shares its wording with no other document SHALL have `rewritten-resolution`.

#### Scenario: A pointer to a text that was not found
- **WHEN** a document says that its text is that of document 003 and no version is stored for 003
- **THEN** the reason is `target-has-no-text`

### Requirement: The second reader finds a false table by itself
The second reading of a PDF SHALL count as glyphs without a letter all characters of an embedded font of which more kinds of space have a box with a width and a height, over the whole file, than have none. Fonts of one name with different programs SHALL be told apart. It SHALL NOT use the stored text or a rule of the first reading to find such a font.

#### Scenario: A page that shows nothing of it
- **WHEN** the spaces of a font on page 1 draw something and page 2 holds letters of that font and no space
- **THEN** the letters of both pages are left out as coded

### Requirement: The second reader leaves out type too small to read by its own measure
The second reading of a PDF SHALL leave out a letter whose type, by the matrix PDFium gives for its text object, is smaller than 1 point and whose box is smaller than 2 points in both directions, and SHALL count it as left out.

#### Scenario: A digit in half-point type
- **WHEN** a page prints a digit in type of half a point
- **THEN** the second reading does not hold it and counts one letter as tiny

### Requirement: A sign without a shape keeps its place in the second reading
A sign that a PDF draws with a glyph of no size, and that the second reader's library leaves out of its text, SHALL stand in the second text as the text the file declares for it. Where no text is declared, the second text SHALL hold a mark for an unknown sign. A sign that is drawn away from the line of the text drawn before it SHALL leave no mark, and a declared text SHALL be read once.

#### Scenario: A declared superscript
- **WHEN** a glyph without a shape is declared as "⁷" after "artikel 145²"
- **THEN** the second text reads "artikel 145²⁷"

### Requirement: A stored letter answers for an unknown sign only at its place
Only a raised or lowered stored letter or digit SHALL answer for that mark, since a space is drawn without a shape too, and only when a stored line holds the same letters on both sides of it, at least 8 in all, with no more letters between them than there are marks. One stored place SHALL answer for one mark, and only a letter that the second text lacks. A letter that lacks without such a mark SHALL still count as a difference.

#### Scenario: A space beside a wrong letter
- **WHEN** the stored line reads "uitstoot van CO7 in de lucht" and the page prints "uitstoot van CO", a space drawn by itself and "in de lucht"
- **THEN** the "7" counts as a difference

#### Scenario: A subscript without a shape
- **WHEN** the stored line reads "uitstoot van CO₂ in de lucht" and PDFium gives "uitstoot van CO", a sign without a shape and "in de lucht"
- **THEN** the line stands and no letter counts as a difference

#### Scenario: A letter that is simply missing
- **WHEN** the stored line reads "uitstoot van CO₂ in de lucht" and PDFium gives "uitstoot van CO in de lucht" and no sign
- **THEN** one letter counts as only in the stored text

### Requirement: A repeat in the second reading is a run
The second reading SHALL leave out a letter as drawn again only when a letter kept before it is the same, as large, and overlaps it by at least 80 % or lies within a tenth of the type size, and when a letter beside it in its text object is drawn again too or it stands there alone.

#### Scenario: A narrow letter drawn twice for weight
- **WHEN** "III" is drawn twice, 0.6 points apart, in type of 10 points
- **THEN** it is read once

#### Scenario: Two texts that cross
- **WHEN** "HAH" and "NAN" are printed over each other, so that their middle letters nearly coincide
- **THEN** both middle letters are read

### Requirement: A stored line may stand as one printed row
The check "pdf-text" SHALL let a stored line stand when its words follow each other on one printed row at the place of its
block, read from PDFium's own boxes, also when the file draws them in another order or sideways. A row SHALL NOT go on
over the start of a column: a rule drawn in the gap, or a strip that stays free through four printed rows whose words
right of it begin at one place. Where PDFium's own order breaks off between two words, a gap wider than the word spaces of
that line SHALL NOT be joined either. Numbers and signs of one or two letters keep the label beside them.

#### Scenario: Words drawn out of order
- **WHEN** a file draws the last words of a line before its first words
- **THEN** the stored line that joins them stands

#### Scenario: Two columns drawn one after the other
- **WHEN** a stored line joins the words of two columns that the file draws one after the other
- **THEN** it does not stand

#### Scenario: A file that draws row by row
- **WHEN** PDFium itself gives the words of two columns as one line
- **THEN** the stored line that joins them still stands: this check does not see that fault

### Requirement: Lines cut too often are counted
Two stored lines whose words follow each other on one line of PDFium's text SHALL count as one cut when the space between
them is at most 1.35 times the median space that the stored text keeps in that line, or 0.6 of the height of the higher word
where it keeps none, and no column begins there. Page headers and footers SHALL NOT count.

#### Scenario: A stretched line
- **WHEN** a justified line with wide word spaces is stored as two lines
- **THEN** the row disagrees and its detail counts one cut on that page

#### Scenario: A space wider than the others
- **WHEN** two texts stand on one row with a space between them that is wider than every word space of that row
- **THEN** no cut is counted

### Requirement: Word spaces are compared
Where the letters of a stored line of 8 letters or more stand once on the page, the check SHALL count each place where the
stored line runs two printed words together, or cuts one. A space narrower than 0.3 of the height of the word SHALL NOT
count as one between two words, nor one before a raised or lowered sign.

#### Scenario: A figure run together with its label
- **WHEN** a page prints a figure and a label beside each other and the stored line holds them as one word
- **THEN** the row disagrees and its detail counts that place

### Requirement: The language of a column is tested against its words
The body blocks of one language on one half of a page SHALL count as one contradiction when together they hold at least
four common words of the other language and ten times as many as of their own. A paragraph printed on both halves of the page
and stored in a language of each SHALL NOT count in a column that also holds a common word of its own outside it: it is a quotation.

#### Scenario: A quotation
- **WHEN** a Dutch column quotes a French sentence
- **THEN** nothing is counted

#### Scenario: A quotation printed in both columns
- **WHEN** a Dutch judgment stands in the Dutch and in the French column of a page, its lines broken otherwise
- **THEN** nothing is counted

#### Scenario: One sentence over a quotation
- **WHEN** a French column holds "Le délégué déclare ce qui suit:" over an answer printed in Dutch in both columns
- **THEN** nothing is counted

### Requirement: The counts of changed paragraphs are made again from the stored lines
The check of the counts SHALL count unchanged, reworded, moved, removed and added paragraphs a second time by the definitions of the comparison and without any of its functions or patterns: the cutting of the stored lines into paragraphs, the reading of headings and their notes, the similarity of two paragraphs and their pairing. Both ways SHALL start from the same two versions, and the page SHALL say so.

#### Scenario: A heading only one way joins to its text
- **WHEN** the comparison leaves "Art. 17 (anciens art. 16 et 17)" a paragraph of its own and the second count joins it to the text under it
- **THEN** the row is a disagreement and says that the two ways cut the text differently

#### Scenario: A list printed elsewhere
- **WHEN** the later version prints one of three identical paragraphs before the two others
- **THEN** both ways count two unchanged and one moved

### Requirement: The counts of changed paragraphs have no tolerance
The verdict of the check of the counts SHALL be agreement only when both ways cut both versions into the same paragraphs and all five counts are the same, and disagreement otherwise. The row SHALL name each count that differs and by how much.

#### Scenario: Text lost in both versions
- **WHEN** one way loses the same paragraph of both versions, so that all counts stay the same
- **THEN** the verdict is disagreement and the summary says how many paragraphs are cut otherwise

#### Scenario: One paragraph more is unchanged
- **WHEN** the second count finds one unchanged paragraph more and one reworded paragraph less
- **THEN** the verdict is disagreement and the summary reads "+1 unchanged, -1 reworded"

### Requirement: No nearest name when two are close
The nearest name of the register SHALL be shown and used only when the name of no other person is as near or one letter further.

#### Scenario: Two names one letter apart
- **WHEN** a sheet prints "Ann Tester" and the register has "Ana Tester" and "Anna Testes"
- **THEN** no nearest name is shown

### Requirement: The reason for a missing version is read from the finder's code
In the check of version starts and ends, a document in which the first way finds no version SHALL have the finder's refusal code as its reason class, and never a class derived from the words of the sentence. Every refusal code SHALL be a reason class of the check.

#### Scenario: The sentence changes
- **WHEN** the finder's sentence for a refusal is worded otherwise and its code stays
- **THEN** the reason class of the row stays

### Requirement: The end of a text is compared in each language
Where closing lines are read, the run of articles SHALL say at which paragraph the text ends in each language, and the check SHALL compare it with the last paragraph the site gives in that language. A difference in one language SHALL be a disagreement. The row SHALL name the paragraphs inside the stored range that are no text of the bill.

#### Scenario: One language ends elsewhere
- **WHEN** both methods give the same range and the Dutch text of the site ends with the dating line
- **THEN** the methods disagree and the row names both Dutch paragraphs

### Requirement: Agreement on one mark is named
Where the methods agree and every one of them takes the last paragraph from the end of the document, or from the heading of the annex, the row SHALL say that no second method confirms the last paragraph. The command and the page SHALL count such rows beside the rows that agree. Two methods that stop before an annex by one rule SHALL be named as one for the last paragraph.

#### Scenario: No closing line
- **WHEN** an adopted text prints no closing line and no annex, and no other document shares its last words
- **THEN** the row agrees, says that no second method confirms the last paragraph, and is counted apart

### Requirement: Another document confirms an end only where it ends
Words that another document holds SHALL confirm the last paragraph only with a closing line behind it, or when that document ends with the same paragraph.

#### Scenario: Another version goes on
- **WHEN** another document prints the same paragraph and more articles behind it
- **THEN** it does not confirm the last paragraph

#### Scenario: Another version ends there too
- **WHEN** another document ends with the same paragraph
- **THEN** the row names that document and is not counted apart

### Requirement: A jump in the printed numbering is a reason
When the article numbers a document prints skip one or more and go on, and the shared wording leaves an edge open, the row SHALL be not comparable with the reason class `numbering-jump` and name both numbers.

#### Scenario: Article 7, then article 10
- **WHEN** a bill prints articles 1 to 7 and then 10 to 22
- **THEN** the reason names articles 7 and 10

#### Scenario: An article read in the wrong language
- **WHEN** the missing number is printed in a block of the other language
- **THEN** the document is not said to skip it

### Requirement: A date inside the text and a misprinted year
The date of one language that stands before the last paragraph of the other SHALL be no edge for the shared wording. A line that holds only a place and a date, or only a date beside another one, SHALL be read as a dating line also when its year has a digit too few or too many.

#### Scenario: A year with three digits
- **WHEN** a bill is closed by "Gegeven te Brussel, 22 juni 206."
- **THEN** that line is the edge of the text

### Requirement: A report is checked by its recitals and requests
For a report that prints the text discussed, the check SHALL read the first recitals A, B, C and the requests 1, 2, 3 behind them, in Dutch and in French, by patterns of its own, and end with the last request and its list. A full stop closes a list of requests. Without a numbered section close behind, or when the requests go on behind that section, this method SHALL give no answer.

#### Scenario: The version runs on
- **WHEN** a stored version of a report goes on behind the last request into the discussion
- **THEN** the methods disagree

### Requirement: Another document confirms an end by its own version
Where no closing line is printed, another document SHALL confirm the last paragraph only when its stored version ends with the same paragraph and something else closes it: a closing line, or a heading where this one ends with the document, or the reverse. Otherwise the row SHALL say that no second method confirms the last paragraph, and be counted apart.

#### Scenario: Two documents that only stop there
- **WHEN** two adopted texts end with the same paragraph and neither prints a closing line or an annex
- **THEN** both rows are marked as not confirmed

#### Scenario: The other version ends earlier
- **WHEN** an annex is taken for text here, and the other document holds the same words behind the end of its version
- **THEN** it confirms nothing

### Requirement: Tables behind a text need two marks
The check SHALL take what follows the last article's page for tables only when the share of figures is high and, besides, either the heading of a table stands at the top, or no heading of an article follows.

#### Scenario: Articles with many amounts
- **WHEN** a third of the words behind the page are figures and "Art. 40" stands among them, without the heading of a table
- **THEN** the text goes on

### Requirement: A second proposal behind signatures is no text of the first
Behind articles that stand under their own type heading and that members dated and signed, the heading of an annex or of another text that opens a page SHALL end the choice of the article run.

#### Scenario: A signed explanatory text
- **WHEN** an explanatory text that quotes an act with its date stands before the proposal
- **THEN** the articles of the proposal are the text

### Requirement: A title is no division
"Eerste", "premier" and like words in front of another word SHALL number a division only when that word names one.

#### Scenario: The title of a budget
- **WHEN** "Eerste aanpassing van de Middelenbegroting" stands above article 1
- **THEN** the text starts below it

### Requirement: The check of the counts leaves notes out by itself
The second count SHALL leave out the footnotes of both versions and the numbers that call them, and join what a page break cuts, by the definitions of the comparison and with none of its functions or patterns. The words the definitions name (with which a sentence begins, which leave one open, the months) are written out in each way; an error in a definition is in both, and the page SHALL say so. It SHALL take the two versions as they were located, with their notes.

#### Scenario: One way leaves a note in
- **WHEN** only one of the two ways keeps a note as a paragraph
- **THEN** the row is a disagreement and says how many paragraphs are cut otherwise
