# bulk-amendments Specification

## Purpose
Read the amendment sheets of the dossiers that were read in bulk: which documents are asked of the Chamber's site and how, how a sheet is read into amendments, what is refused instead of guessed, and how a reader of the site can tell that software, and no editor, read an amendment.

## Requirements

### Requirement: Amendment sheets of bulk dossiers are obtained and read
A command taking a legislature SHALL, for every Chamber document the dossier pages list as an amendment sheet, obtain the PDF through the bounded fetcher, store the copy and its text blocks as the bulk text step does, and read the amendments from that text. It SHALL NOT request any other document, SHALL NOT find text versions again, and SHALL NOT open review items.

#### Scenario: Dossier with two sheets, a report and an adopted text
- **WHEN** the command is run for the legislature
- **THEN** the two sheets are requested and read, and the report and the adopted text are not requested

#### Scenario: Versions and their counts are left as they are
- **WHEN** a sheet of a dossier with stored text versions is read
- **THEN** the versions and the stored paragraph counts of that dossier are unchanged

### Requirement: The stored text of a sheet is searchable
The text stored for an amendment sheet SHALL be stored through the same step as any document text, so that the search finds its paragraphs (on PostgreSQL without a separate run of the index command) and the search page counts the sheet among what is searched.

#### Scenario: Sheet stored by the bulk step
- **WHEN** `import_amendments` has stored the text of a sheet
- **THEN** a word of a justification on it is found by the search, labelled as a passage from an amendment sheet

### Requirement: One sheet at a time, resumable
Each sheet SHALL be stored in a transaction of its own, after the dossier is locked. A sheet whose text was read from the listed file by the running extractor and whose amendments were read by the running reader SHALL NOT be requested or read again. A sheet whose text is held and whose amendments were read by another reader version, or not at all, SHALL be read again from the stored text without a request. A copy already in the archive SHALL be used instead of a request.

#### Scenario: Second run
- **WHEN** the command is run again right after a complete run
- **THEN** no request is made and no sheet is read

#### Scenario: New reader version
- **WHEN** the reader's version has changed since the sheets were read
- **THEN** every stored sheet is read again from its stored text and no request is made

### Requirement: The plan can be printed without a request
With `--dry-run` the command SHALL print how many sheets are listed, how many are up to date, how many will be read again from stored text, how many from the archive, how many will be asked of the site with the estimated duration at the configured pause, and how many are not asked for (no file listed, listed over the size limit), and SHALL make no request and write nothing.

#### Scenario: Dry run
- **WHEN** the command is run with `--dry-run`
- **THEN** the counts and the duration are printed, no request is made and no row is written

### Requirement: Limit, stop rules, log and exit status
`--limit N` SHALL end the run after N sheets for which the site was asked or a stored text was read. A sheet that is up to date, and a sheet for which nothing can be done (no file listed, listed over the size limit, an archived copy that cannot be read), SHALL NOT be counted, so that the same command with the same limit goes on where the last run stopped. A refusal by the database of what was read from one sheet SHALL be reported as a problem of that sheet, leave what was held for it, and not end the run. The run SHALL stop by itself after a configurable number of failed requests in a row or of answers that are not a PDF. The command SHALL write one line per sheet to a log file with the outcome, whether a request was made, and what was read (state, amendments read, amendments not read, each reason). It SHALL exit with an error when a request failed, a file was not a PDF or could not be read, the run was ended by a stop rule or interrupted, or any sheet was refused or read in part. Reaching the limit SHALL NOT be an error.

#### Scenario: Something was not read
- **WHEN** every request succeeds and one amendment of one sheet could not be placed
- **THEN** the command names the sheet and the reason and exits with an error

#### Scenario: Limit reached
- **WHEN** the command is run with `--limit 1` and two sheets wait
- **THEN** one sheet is read, the command says the limit was reached and exits without error

#### Scenario: Sheets that can never be read come first
- **WHEN** the first sheets in number order have no file or are listed over the size limit, and the command is run twice with `--limit 1`
- **THEN** each run reports those sheets, and the first run reads the first sheet that can be read and the second run the next one

#### Scenario: The database refuses one sheet that is read again
- **WHEN** the stored sheets are read again by a new reader and the database refuses a value read from one of them
- **THEN** that sheet is logged as a problem, its earlier reading is kept, and the other sheets are read

### Requirement: Case-file dossiers are left alone
The command SHALL skip a dossier that has a case file or holds records from one, and SHALL repeat the check inside the transaction that writes.

#### Scenario: Curated dossier
- **WHEN** the legislature contains a dossier with a case file that lists an amendment sheet
- **THEN** no request is made for that sheet and its amendments keep the origin "editor"

### Requirement: What cannot be placed is not read
The reader SHALL store an amendment as not read, with the reason and with no part of its text other than its heading, the lines printed in brackets under it and its signature lines where the requirements on the names of an amendment that is not read keep them, when: its number occurs twice on the sheet; its heading carries words in brackets the reader does not know; no target line follows the heading; the heading or a withdrawal or sub-amendment marker is printed in one language only; a heading of the amendment printed beside it is missing, or the next number on the sheet is not the following one, so that words of another amendment may stand under it; a line in it looks like a heading and was not read as one; its text stands in several columns within one language (a table) or runs across both language columns; a line in capitals is not a known heading, in its text or after its justification began; a quotation mark closes wording the instruction did not open; or it has no amending text. The justification of an amendment runs to the next heading, and the reader SHALL NOT take into it what an amendment does not print there: when a second justification heading follows, a target line marked as new, or an article line followed within two paragraphs by wording in quotation marks, the amendment SHALL be stored as not read, because an annex or another amendment under a heading the reader does not know may stand there. An article line alone SHALL NOT have that effect, since a justification may comment article by article. When a line reads as a heading whose number the sheet already holds in that language, both that amendment and the amendment the line stands in SHALL be stored as not read. When a minister's title is not followed by a name, or the last line of an amendment reads like a signature the reader does not know, the amendment SHALL be stored as not read. A sheet in whose text no amendment heading is found SHALL be stored as refused with that reason. The reading of a sheet SHALL carry a note, and the sheet SHALL count as read in part, when lines before its first heading read like part of an amendment (a justification heading, an article line), when the sheet does not start at the number after the last number of the amendment sheet listed before it (as far as that sheet was read), or when the first amendment sheet listed for a dossier does not start at number 1; the note about the start SHALL be brought up to date when the sheet before is read later. Nothing that was not read SHALL be shown or exported as an amendment's text, or be matched against a change.

#### Scenario: Budget table inside an amendment
- **WHEN** amendment 6 of a sheet prints a table in four columns and the other amendments are plain text
- **THEN** the other amendments are read, amendment 6 is stored as not read with the block the table starts at, and the sheet counts as read in part

#### Scenario: Sheet that is not a sheet of amendments
- **WHEN** a document listed as an amendment sheet holds no amendment heading
- **THEN** its text is stored, no amendment is stored, and the sheet's reading says why

#### Scenario: Gap in the numbering
- **WHEN** a sheet prints amendment 14 and then amendment 16
- **THEN** amendment 14 is stored as not read, amendment 16 is read, and the sheet carries a note that its numbers are not consecutive

#### Scenario: Wrapped line that looks like a heading
- **WHEN** running text wraps to a line starting "nr. 20 van 20 juli 1970"
- **THEN** no amendment 20 is started

#### Scenario: Opinion printed after the last amendment
- **WHEN** the justification of the last amendment of a sheet is followed by "ADVIES VAN DE RAAD VAN STATE" and the text of that opinion
- **THEN** that amendment is stored as not read with the line in capitals as the reason, and no word of the opinion is stored as its justification

#### Scenario: Justification that comments article by article
- **WHEN** a justification prints "Art. 134/1" on a line of its own, a sentence about that article, and "Art. 134/2" with another sentence
- **THEN** the amendment is read and those lines are part of its justification

#### Scenario: Running text that reads as an earlier heading
- **WHEN** a line of the justification of amendment 2 reads "Nr. 1 van de heer Loones, dat hetzelfde beoogt."
- **THEN** amendments 1 and 2 are both stored as not read, each with its reason

#### Scenario: Sheet that starts after a gap
- **WHEN** the sheet listed before ends at amendment 2 and this sheet starts at amendment 4
- **THEN** the amendments of this sheet that were read stay read, its reading carries a note naming both numbers, and it counts as read in part

#### Scenario: Amendment under an unknown heading at the top of a sheet
- **WHEN** an article line and a justification heading stand before the first heading the reader knows
- **THEN** the reading of the sheet carries a note with the place, and the sheet counts as read in part

### Requirement: Who read an amendment is recorded
Every amendment and every sheet's reading SHALL carry its origin, "software" when read by the bulk step or the refresh and "editor" when read for a case file, and the version of the reader. Amendments stored before this requirement SHALL have the origin "editor".

#### Scenario: Read in bulk
- **WHEN** a sheet of a bulk dossier is read
- **THEN** its amendments and its reading have the origin "software" and the reader's version

### Requirement: A rebuild of the sheets from the archive only
With `--archive-only` the bulk amendment step SHALL make no request. A sheet whose stored text is current and whose
reading is not SHALL be read again from that text, and a sheet whose last kept answer is a PDF SHALL be read from the
archive. A sheet that would need a request (no PDF kept for its address, a file listed and not over the size limit)
SHALL be counted as waiting for a run that may ask the site and SHALL be left as it is; a sheet with no file or
listed over the size limit SHALL be reported as such, not as waiting. A waiting sheet SHALL NOT be
logged, SHALL NOT use up the limit and SHALL NOT be an error. The command SHALL print the number of waiting sheets.
The switch SHALL be refused together with `--refetch-unreadable`.

#### Scenario: New reader version
- **WHEN** the reader version changed and every sheet's text is stored
- **THEN** every sheet is read again from its stored text and no request is made

#### Scenario: Sheets never obtained
- **WHEN** two sheets have no copy in the archive and the command runs with `--archive-only`
- **THEN** no request is made, no reading is stored, and the command reports 2 waiting sheets

### Requirement: The plan counts a sheet as archived only when its last kept answer is a PDF
The dry run SHALL count a sheet as read from the archive only when the last answer kept for its address is a PDF,
which is how the run reads it. A sheet whose last kept answer is something else SHALL be counted among the requests.
With `--archive-only` and no limit the number of requests SHALL equal the number of sheets the run leaves waiting, and
those sheets SHALL NOT be counted against the limit. With a limit the dry run counts each archived copy and each stored
text against the limit before it is read, while the run does not count one that turns out unreadable; the run SHALL
then go on past it, so it MAY leave more sheets waiting than the dry run's requests, and SHALL NOT leave fewer.

#### Scenario: Maintenance page kept for a sheet
- **WHEN** the site answered a sheet's address with a maintenance page and that answer was kept
- **THEN** the dry run counts the sheet as a request, not as in the archive, and a run with `--archive-only` leaves it waiting

#### Scenario: A limit and an archived copy that cannot be read
- **WHEN** the first sheet's archived PDF cannot be read, the second has no copy, and the command runs with `--archive-only --limit 1`
- **THEN** the dry run counts the first sheet against the limit and 0 requests, and the run stores no reading, does not count the
  first sheet against the limit and leaves the second waiting

### Requirement: Names of an amendment that is not read
An amendment that is not read SHALL keep the signature lines read under it only when every reason is on a fixed list of reasons that concern its wording alone: a quotation mark, wording announced and missing, a missing target line, a line in capitals, a table, text across both columns, an annex put in place, no amending text in one language, or a withdrawal marker in one language. With any other reason it SHALL keep none.

#### Scenario: A quotation mark that decides only the wording
- **WHEN** an amendment is not read because a quotation mark closes what nothing opened, and two names are printed under its justification
- **THEN** the two names are its signature lines, and nothing of its text is stored

#### Scenario: A number is missing on the sheet
- **WHEN** a sheet goes from amendment 1 to amendment 3
- **THEN** amendment 1 is not read and has no signature line

#### Scenario: No target line, and names under the text
- **WHEN** neither column prints a target line, and two names close the Dutch column
- **THEN** the amendment is not read and the two names are its signature lines

### Requirement: No name is kept while a line that was not read may change them
An amendment that is not read SHALL keep no name when a line under its heading that was not read may itself be a name, a minister's title, or the beginning of another amendment or of an annex; when a place that was not read lies between two names; or when names stand behind a line in capitals that both columns print. An annex that begins on a page behind the last name SHALL NOT count; under a line in capitals that is no title of an annex, only when it holds no name of a member.

#### Scenario: One column was not read and a name stands in it
- **WHEN** the Dutch column was not read from a line in capitals on, and one name stands at the foot of each column
- **THEN** the amendment keeps neither name

#### Scenario: A heading the reader does not know
- **WHEN** an amendment without a target line is followed by "Nr. 2 vn de heer Ander" with its own text and names
- **THEN** the first amendment keeps no name

#### Scenario: An opinion behind the names
- **WHEN** two ministers sign and an opinion of the Council of State begins on a later page
- **THEN** the amendment keeps the two ministers

### Requirement: The names of an amendment that is not read are shown with the reason
The amendments page SHALL show the kept names beside the reason, each joined to a person as those of any other amendment. The amendment SHALL stay listed as not read.

#### Scenario: The list of what was not read
- **WHEN** an amendment that is not read keeps two names
- **THEN** the list "Not read" prints both names and the reason, and the amendment stands nowhere else on the page

### Requirement: A list of changes needs no target line
Where both columns print directly under the heading "De volgende wijzigingen aanbrengen:" and "Apporter les modifications suivantes:", that line SHALL be the amendment's instruction and the amendment SHALL be read without a target line, as each change of the list names its own.

#### Scenario: Changes to several requests of a resolution
- **WHEN** the heading is followed by the order, "1° vóór verzoek 1 ..." and "2° na punt 4 ..."
- **THEN** the amendment is read, with the order and its changes as instructions and no target

### Requirement: A list of changes that does not say what it changes is not read
An amendment that opens with the order of a list of changes, has no target line and amends no other amendment SHALL NOT be read when only one column prints the order, when no numbered or lettered change follows it, when the columns number the changes differently, or when a change does not name a provision outside its quoted words.

#### Scenario: A change that names no article
- **WHEN** the order is followed by "1° het eerste lid weglaten;"
- **THEN** the amendment is not read

#### Scenario: An order that points to an article the sheet does not name
- **WHEN** the paragraph under the heading is "In hetzelfde artikel de volgende wijzigingen aanbrengen:"
- **THEN** the amendment is not read
