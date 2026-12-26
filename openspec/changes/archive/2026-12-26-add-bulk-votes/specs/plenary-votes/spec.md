## ADDED Requirements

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
When the roll calls of a case file are imported for a sitting that was read in bulk, the system SHALL remove the votes, questions and ballots read by software for that sitting, mark the sitting as not read in bulk, store the editor's roll calls, and report the removal in the import's messages. The bulk step SHALL then leave the sitting alone.

#### Scenario: Case file imported after the bulk step
- **WHEN** a sitting holds five votes read in bulk and a case file with one roll call of that sitting is imported
- **THEN** the sitting holds that one roll call with origin "editor", the import says that five software records were removed, and the next bulk run counts the sitting as an editor's
