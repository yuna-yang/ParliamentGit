## MODIFIED Requirements

### Requirement: Every numbered vote of a report is read from its printed markers
The reader SHALL find the votes of a report from the markers the report prints: the vote marker with its number in the body, the count printed at the vote, the heading of each list in the annex, the labels of the answers and the names between them. It SHALL read the layouts of legislature 56 (headings as heading elements or as paragraph styles, a table of contents before the date, the two languages of the annex heading in either order) and of legislature 55. For each vote it SHALL store the number in the sitting, the counts printed at the vote and with the list, the names per answer as printed, and, for the vote and for every further question the house applied its result to, the question and the agenda heading as printed in both languages, the sentence stating the result when it stands right after the vote, and the anchor of the heading in the official file. An electronic count, for which the report prints the number of supporters and no names, SHALL be stored as a count without ballots. A marker SHALL be read in either order of its two words ("(Stemming/vote 12)", "(Vote/stemming 12)"), with or without spaces between its parts ("(Stemming/vote1 )"), and the marker of an electronic count ("(Elektronische telling/comptage électronique 1)") SHALL state that form. A heading of the annex SHALL be read in either language order, with any dash and with or without spaces around it and before its number; a status printed in brackets after it SHALL be read: "(geannuleerd/annulé)" marks the vote annulled, and any other status makes the vote not read with that status in the reason. A vote the report states annulled, in the annex or by a sentence of the body ("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)"), SHALL be stored with the status "annulled", no counts and no ballots, whatever names are printed under it; such a sentence SHALL NOT be taken for a remark about a vote. A list of names SHALL end at any paragraph shaped like a heading (":" and a number at its end); a heading of that shape that the reader does not know SHALL be listed with the sitting, and the paragraphs under it SHALL NOT be read. The section of electronic counts ("ELEKTRONISCHE TELLING / COMPTAGE ELECTRONIQUE") SHALL open the annex as the section of the lists of names does, whatever sentence before it says that the report has no annex. The form of a vote SHALL be what the report states: by the words of its marker, its block of counts or the sentence of an electronic count in the body, otherwise by its heading in the annex; where the body and the annex state different forms the vote SHALL be not read. A question SHALL be marked as carried over only when the question whether the result of an earlier vote also holds stands before its marker, in any wording the report prints it ("de vorige stemming" / "du vote précédent", "een vorige stemming" / "d’un vote précédent", or a vote named by its number). "De vorige stemming" SHALL mean the vote taken just before the marker; "een vorige stemming" SHALL mean the vote the marker names, taken earlier in the sitting; a number SHALL be the marker's. A carry-over that fails its condition, or whose two languages ask about different votes, SHALL mark that question as not read with the reason and SHALL NOT make the vote taken not read. The result of an electronic count SHALL be read from "Uitslag van de telling: n leden hebben JA geantwoord" or from "Er branden n groene lichtjes; de andere lichtjes spelen geen rol."; a count whose body prints no figure SHALL be read from its line in the annex. A vote after which the report states "n leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." (or the French) SHALL be stored with the status "no-quorum" and n as the members who took part, with its counts and names as printed, and SHALL be shown as "quorum not reached, n took part", never as rejected. The reader SHALL NOT use the cross-check's recogniser or import anything from it. Counts per language group SHALL be stored where the report prints them. The reader SHALL NOT take any text from script or style elements of the file.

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
- **WHEN** the body marks "(Elektronische telling/comptage électronique 1)", states the result as "Er branden 76 groene lichtjes; de andere lichtjes spelen geen rol.", prints "Dit verslag heeft geen bijlage." and then the section of electronic counts with "Ja 76 Oui"
- **THEN** vote 1 is stored as a count of 76, read, with 76 as its figure at the vote, and not carried over

#### Scenario: A quorum count whose body prints no figure
- **WHEN** the body marks a count and prints only "Het quorum is niet bereikt." after it, and the annex prints "Ja 75 Oui"
- **THEN** the count is read with 75 from the annex and no figure at the vote, and the sentence is its result

#### Scenario: Quorum not reached
- **WHEN** the marker of vote 1 is followed by "65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." and the annex lists 0, 65 and 0 names
- **THEN** vote 1 is read with the status "no-quorum", 65 members who took part, the 65 names as ballots, and no rejection is stated

#### Scenario: An annulled vote
- **WHEN** the body states "(Stemming nr. 43 is geannuleerd.)" and "(Le vote n° 43 est annulé.)" after vote 42, and the annex heads "Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)" over a full list
- **THEN** vote 43 is stored as annulled without counts or ballots, and vote 42 keeps its names and no remark

#### Scenario: A marker without counts and without the question about an earlier result
- **WHEN** vote 1 was taken, and a later question is followed by a marker of vote 1 with neither counts nor the question whether its result holds
- **THEN** vote 1 stays read, and that question is marked as not read with the reason and not carried over

#### Scenario: The question about a previous vote that it does not name
- **WHEN** after vote 2 is taken, "Mag de uitslag van een vorige stemming ook gelden voor deze stemming? (Ja)" and "Peut-on considérer que le résultat d’un vote précédent est valable pour celui-ci? (Oui)" stand before the marker of vote 1 (sitting 102, vote 37)
- **THEN** the question keeps its own text and document number, is marked as carried over with nothing marked as not read, and vote 1 is read

#### Scenario: The previous vote is not the marker's
- **WHEN** after votes 1 and 2 are taken, "Mag de uitslag van de vorige stemming ook gelden" stands before a marker of vote 1
- **THEN** vote 1 stays read, and that question is marked as not read because vote 1 is not the vote taken just before it

### Requirement: A vote that does not add up is stored as not read
A problem SHALL mark the smallest unit it touches: a question, the names of a vote, or the vote. A vote SHALL be stored with ballots only when the number of names printed under each answer equals the count printed with the list. A vote whose names cannot be read, whose list is shorter than its count in the middle of the annex, that has no list of names in an annex that exists, whose marker fits no rule, or that appears in the annex and not in the body SHALL be stored as not read with the reason in words, without ballots and without any count taken from its names, and SHALL be counted. Where the report itself prints no names for a vote whose counts it prints (it has no annex section; the annex states that the detail of the vote is not available for technical reasons; the file ends after a count with no name under it), the vote SHALL be read with its counts, without ballots, and with the reason the names are not printed. Where the report prints two different values for one vote (the counts at the vote and with the list; a total that is not the sum of the counts; the members who took part and a total; the references of the Dutch and the French question), the vote SHALL be read, both values SHALL be kept with their source and place and a note in words ("printed total 141; the counts add up to 145"), the ballots SHALL be the names printed with the list, and nothing SHALL be corrected. A file that is not a report, that prints no date line of a sitting, that prints another date than the list gives for the sitting, or that names another sitting SHALL be refused whole with the reason, and no vote stored from it: a page without a date line SHALL NOT be stored as a sitting without votes, however long it is. A refused file SHALL leave no vote read by software stored for the sitting, also when an earlier copy of the report had been read; the sitting is asked for again by the next run.

#### Scenario: One name missing
- **WHEN** the list prints "Ja 3" and two names stand under it
- **THEN** the vote is stored as not read, the reason gives both figures, and no ballot is stored for it

#### Scenario: Report without an annex
- **WHEN** a report prints a vote with its counts and has no annex of names
- **THEN** the vote is read with the counts printed at the vote, no ballot, and the reason that the report prints no names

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
- **WHEN** the report is dated a day other than the list gives for that sitting
- **THEN** the report is refused, no vote of it is stored and the sitting's page gives the reason

#### Scenario: A page without a date line
- **WHEN** the site answers with fourteen paragraphs of a maintenance notice that print no date of a sitting
- **THEN** the file is refused with that reason, and the sitting is not shown as read without votes

### Requirement: A vote is linked to a dossier only by a printed document number
The system SHALL store, for each question, the document references the report prints in the question, or, when no question is printed for the vote, in the agenda heading above it, each as printed with the dossier number it names and where it was printed. A question SHALL be shown under a dossier only when such a reference names the dossier's number in the sitting's legislature. No link SHALL be made from a date, a title or the order of the agenda. A printed question SHALL be taken for the question of a vote only when nothing but the sentences of the voting itself, or an explanation of vote (a numbered speech or a member asking the floor, followed by "Begin van de stemming" before the marker, with no heading or second question between), stands between it and the marker of that vote; a question followed by other text was put to no numbered vote and SHALL be listed with the sitting, and a vote that follows it under the same heading without a question of its own SHALL be stored without reference and without kind, not taken from the heading either. Where the Dutch and the French question print different references, no reference SHALL be stored for that question, which SHALL be marked with both as printed. A reference printed without brackets as "verslag nr. 519/1" / "rapport n° 519/1" SHALL be read. A bracket of the shape of a reference whose number after the stroke has more than three digits (a pair of years, another numbered act) SHALL NOT be stored as a reference and SHALL be listed with the sitting. What was voted on (amendment, article, point, whole text, motion) SHALL be stored only when the first words of the printed line say so, with those words; otherwise it SHALL be shown as "kind not stated". Coverage SHALL count the questions that print the number of exactly one stored dossier, of more than one, of none that is stored, and no number at all.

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

#### Scenario: An explanation of vote
- **WHEN** "Stemming over amendement nr. 1 ... (1131/4)" is followed by "07.01 Dieter Keuten (VB): Ik wil mijn stemverklaring ...", the chair's thanks, "Begin van de stemming" and the marker
- **THEN** the question, its kind and "(1131/4)" belong to that vote, and nothing is listed as not placed

#### Scenario: The two languages print different documents
- **WHEN** the Dutch question prints "(1696/5)" and the French "(1695/5)"
- **THEN** no reference is stored for the question, it is shown under neither dossier, and the vote keeps a conflict with both references

### Requirement: Pages of sittings
The system SHALL serve a list of the plenary sittings of a legislature and a page per sitting. The list SHALL show for each sitting its date, the state of its report as the Chamber lists it, a link to the official report, and what this site holds of it (read with its counts, the votes annulled among them, not read yet, refused, not published, read for a case file). The page of a sitting read in bulk SHALL state that the votes were read by software and not checked by an editor, and show every vote with its counts, its questions, headings and results as printed, the printed references with the dossiers they name, the names per answer as printed, the votes that were not read with their reasons and without names, the votes the report states annulled under a heading of their own, with where the report says so and no count or name, a vote without quorum as "quorum not reached, n took part", the values the report prints twice for a vote ("the sources differ") with both values, the reason the names of a vote are not printed, and a question marked as not read with its reason, and, under a heading of their own, the texts of the report the reader gave to no vote, each with the reason. It SHALL NOT show any total per political group or per person, and counts per language group only where the report prints them. A legislature or sitting of which nothing is stored or listed SHALL answer "not found".

#### Scenario: Sitting read in bulk
- **WHEN** a reader opens the page of a sitting with five votes read
- **THEN** the notice, the five votes with their names and the link to the official report are shown, and no name is a link

#### Scenario: Sitting of a case file
- **WHEN** a reader opens the page of a sitting read for a case file
- **THEN** the page says that only the votes of that dossier are stored and links to the dossier's Votes page

#### Scenario: Unknown sitting
- **WHEN** a reader asks for a sitting that is neither stored nor listed
- **THEN** the answer is "not found"
