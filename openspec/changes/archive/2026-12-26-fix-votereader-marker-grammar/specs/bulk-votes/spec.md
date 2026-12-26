## MODIFIED Requirements

### Requirement: Every numbered vote of a report is read from its printed markers
The reader SHALL find the votes of a report from the markers the report prints: the vote marker with its number in the body, the count printed at the vote, the heading of each list in the annex, the labels of the answers and the names between them. It SHALL read the layouts of legislature 56 (headings as heading elements or as paragraph styles, a table of contents before the date, the two languages of the annex heading in either order) and of legislature 55. For each vote it SHALL store the number in the sitting, the counts printed at the vote and with the list, the names per answer as printed, and, for the vote and for every further question the house applied its result to, the question and the agenda heading as printed in both languages, the sentence stating the result when it stands right after the vote, and the anchor of the heading in the official file. An electronic count, for which the report prints the number of supporters and no names, SHALL be stored as a count without ballots. A marker SHALL be read in either order of its two words ("(Stemming/vote 12)", "(Vote/stemming 12)"), with or without spaces between its parts ("(Stemming/vote1 )"), and the marker of an electronic count ("(Elektronische telling/comptage électronique 1)") SHALL state that form. A heading of the annex SHALL be read in either language order, with any dash and with or without spaces around it and before its number; a status printed in brackets after it SHALL be read: "(geannuleerd/annulé)" marks the vote annulled, and any other status makes the vote not read with that status in the reason. A vote the report states annulled, in the annex or by a sentence of the body ("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)"), SHALL be stored with the status "annulled", no counts and no ballots, whatever names are printed under it; such a sentence SHALL NOT be taken for a remark about a vote. A list of names SHALL end at any paragraph shaped like a heading (":" and a number at its end); a heading of that shape that the reader does not know SHALL be listed with the sitting, and the paragraphs under it SHALL NOT be read. The section of electronic counts ("ELEKTRONISCHE TELLING / COMPTAGE ELECTRONIQUE") SHALL open the annex as the section of the lists of names does, whatever sentence before it says that the report has no annex. The form of a vote SHALL be what the report states: by the words of its marker, its block of counts or the sentence of an electronic count in the body, otherwise by its heading in the annex; where the body and the annex state different forms the vote SHALL be not read. A question SHALL be marked as carried over only when the question whether the result of an earlier vote also holds stands before its marker, also when the vote is then not read. The reader SHALL NOT use the cross-check's recogniser or import anything from it. Counts per language group SHALL be stored where the report prints them. The reader SHALL NOT take any text from script or style elements of the file.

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
