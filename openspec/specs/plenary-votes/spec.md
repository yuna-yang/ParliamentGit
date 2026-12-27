# plenary-votes Specification

## Purpose
TBD - created by archiving change add-plenary-votes. Update Purpose after archive.

## Requirements

### Requirement: Roll calls with every printed name
For each vote in an agenda item that cites the dossier, the system SHALL store the roll call with the counts and one ballot per name printed in the annex. Import SHALL stop when an annex count differs from the number of names printed, when a name is printed twice, or when a vote announced in the body has no annex.

#### Scenario: Names do not add up
- **WHEN** the annex says four members voted yes and prints three names
- **THEN** import stops naming the vote and no record of the case changes

### Requirement: Counts are cross-checked
The system SHALL store the count block printed in the body beside the annex counts and SHALL record whether they agree. A disagreement SHALL be shown on the votes page and opened as a review item.

#### Scenario: Body and annex differ
- **WHEN** the body prints two abstentions and the annex one
- **THEN** both are stored, the page says so, and a review item is opened

### Requirement: One decision per question
The system SHALL store one decision for every vote marker, distinguishing a vote that was taken from the application of the previous vote's result to a further question, with the subject and result sentences as printed and the document references as printed.

#### Scenario: Result of the previous vote applied
- **WHEN** the report repeats a vote number without counts after the house agreed that the previous result also holds
- **THEN** a second decision is stored for the same roll call, marked as carried over, with its own subject and result sentence

### Requirement: Links are the editor's and must fit exactly
A decision SHALL be linked to an amendment or to the whole text only by a link in the manifest carrying a guard phrase and a note. Import SHALL stop when a link fits no decision or more than one. A decision without a link SHALL be shown with its printed subject, marked as not linked, and listed for review.

#### Scenario: Ambiguous link
- **WHEN** a link's guard phrase occurs in two decisions of the same vote
- **THEN** import stops saying two decisions carry that subject

### Requirement: Withdrawal by quoted statement
A withdrawal SHALL be recorded only with a verbatim quote that occurs in exactly one stored paragraph of the sitting, and SHALL be shown as withdrawn and not voted on.

#### Scenario: Quote not in the report
- **WHEN** the quoted words are not found in the stored paragraphs
- **THEN** import stops

### Requirement: Same person only on full name
A listed author and a name in a vote annex SHALL be treated as the same person only when all their name words are equal; otherwise the page SHALL say that the author is not among the recorded names, or cannot be told apart.

#### Scenario: Shared family name
- **WHEN** two members share a family name
- **THEN** an author is matched only to the member whose given name also matches

### Requirement: Votes page states the record
The votes page SHALL show, per decision, the question and result as printed, the counts, the editor's link with its note, how each member who tabled an amendment in the dossier voted, all names, and the speakers of the item, each with a link to the stored paragraph. It SHALL NOT state why anyone voted as they did.

#### Scenario: Sponsor voted against own amendment
- **WHEN** the member who tabled the linked amendment is recorded under "no"
- **THEN** the page says that this member, who tabled this amendment, voted no, and names the annex entry

### Requirement: Vote expectations
The case check SHALL verify declared counts of a vote, declared ballots of named members, and declared decisions.

#### Scenario: Wrong ballot expected
- **WHEN** the manifest expects a member under "yes" who is recorded under "no"
- **THEN** the check fails naming member, vote and both choices

### Requirement: A republished report leaves a trace on every dossier it affects
When a report is found changed at the source during the import of one dossier, the records read from the earlier copy SHALL be replaced, and every other dossier that had records from that sitting SHALL receive an open review item saying so. The votes page of such a dossier SHALL show that message and SHALL NOT say that no votes are stored.

#### Scenario: Two dossiers share a sitting
- **WHEN** dossier A is imported after the report of a sitting changed, and dossier B also had votes from that sitting
- **THEN** dossier B has an open review item naming the sitting and dossier A, and its votes page shows it

### Requirement: A question far from its vote is sent to review
When the question printed for a vote stands more than eight paragraphs before the vote marker, the system SHALL open a review item asking an editor to confirm that it is the question of this vote.

#### Scenario: Distant question
- **WHEN** a vote marker follows its "Stemming over" sentence by twelve paragraphs
- **THEN** the decision is stored and a review item is opened for it

### Requirement: Plenary page is limited to the dossier
The plenary record page of a dossier SHALL show only the paragraphs of agenda items in which the dossier has a decision or a speaker, and the annexes of its own votes.

#### Scenario: Another dossier's item in the same sitting
- **WHEN** paragraphs of another dossier's agenda item are stored for the same sitting
- **THEN** they do not appear on this dossier's plenary page

### Requirement: The Votes page shows votes read in bulk for the dossier
The Votes page of a dossier SHALL also show, under a heading of their own and after the decisions of a case file, the questions of votes read in bulk for which the report prints the dossier's number. It SHALL state that they were read by software, with the reader's version, and not checked by an editor, and that the printed number is the only tie to the dossier. For each question it SHALL show the question, agenda heading and result as printed, what was voted on or "kind not stated", the printed references, the counts, the names per answer as printed (once per vote), any printed remark with the statement that it is not applied, and links to the sitting's page and to the official report at the agenda item. It SHALL list the votes that print the dossier's number and were not read, each with its reason and without names, and SHALL say how many of the listed sittings have been read. It SHALL NOT show totals per political group or per person, and SHALL NOT state why anyone voted as they did.

#### Scenario: Dossier read in bulk
- **WHEN** a report that was read prints the dossier's number for an amendment vote and for the vote on the whole
- **THEN** both questions are shown with the notice, their printed sentences, counts and names, and the page does not say that no votes are stored

#### Scenario: A vote that was not read
- **WHEN** a vote that prints the dossier's number was stored as not read
- **THEN** it is listed with its reason and a link to the official report, and no name or count taken from names is shown for it

#### Scenario: Nothing printed for the dossier
- **WHEN** no report that was read prints the dossier's number
- **THEN** the page says that no plenary votes are stored and how many of the listed sittings have been read

### Requirement: An editor's import takes over a sitting read in bulk
When the roll calls of a case file are imported for a sitting that was read in bulk, the system SHALL remove the votes, questions and ballots read by software for that sitting, mark the sitting as not read in bulk, store the editor's roll calls, and report the removal in the import's messages. The sitting SHALL then take the date its report prints at its top, and keep no second date from the bulk reading. The bulk step SHALL then leave the sitting alone.

#### Scenario: Case file imported after the bulk step
- **WHEN** a sitting holds five votes read in bulk and a case file with one roll call of that sitting is imported
- **THEN** the sitting holds that one roll call with origin "editor", the import says that five software records were removed, and the next bulk run counts the sitting as an editor's

#### Scenario: Case file imported for a sitting read in bulk under the list's later day
- **WHEN** a sitting read in bulk is stored under the list's date 2024-05-03 with its report's date 2024-05-02 beside it, and a case file reads that report, the same copy or a republished one
- **THEN** the sitting is dated 2024-05-02 and holds no second date
