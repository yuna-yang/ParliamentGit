## MODIFIED Requirements

### Requirement: What cannot be placed is not read
The reader SHALL store an amendment as not read, with the reason and with no part of its text other than its heading, the lines printed in brackets under it and its signature lines where the requirement "Names of an amendment that is not read" keeps them, when: its number occurs twice on the sheet; its heading carries words in brackets the reader does not know; no target line follows the heading; the heading or a withdrawal or sub-amendment marker is printed in one language only; a heading of the amendment printed beside it is missing, or the next number on the sheet is not the following one, so that words of another amendment may stand under it; a line in it looks like a heading and was not read as one; its text stands in several columns within one language (a table) or runs across both language columns; a line in capitals is not a known heading, in its text or after its justification began; a quotation mark closes wording the instruction did not open; or it has no amending text. The justification of an amendment runs to the next heading, and the reader SHALL NOT take into it what an amendment does not print there: when a second justification heading follows, a target line marked as new, or an article line followed within two paragraphs by wording in quotation marks, the amendment SHALL be stored as not read, because an annex or another amendment under a heading the reader does not know may stand there. An article line alone SHALL NOT have that effect, since a justification may comment article by article. When a line reads as a heading whose number the sheet already holds in that language, both that amendment and the amendment the line stands in SHALL be stored as not read. When a minister's title is not followed by a name, or the last line of an amendment reads like a signature the reader does not know, the amendment SHALL be stored as not read. A sheet in whose text no amendment heading is found SHALL be stored as refused with that reason. The reading of a sheet SHALL carry a note, and the sheet SHALL count as read in part, when lines before its first heading read like part of an amendment (a justification heading, an article line), when the sheet does not start at the number after the last number of the amendment sheet listed before it (as far as that sheet was read), or when the first amendment sheet listed for a dossier does not start at number 1; the note about the start SHALL be brought up to date when the sheet before is read later. Nothing that was not read SHALL be shown or exported as an amendment's text, or be matched against a change.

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

## ADDED Requirements

### Requirement: Names of an amendment that is not read
An amendment that is not read SHALL keep the signature lines read under it when every reason concerns its wording alone: a quotation mark, wording that is announced and missing, a missing target line, a line in capitals, a table, text across both columns, an annex the instruction puts in place, no amending text in one language, or a withdrawal marker in one language. It SHALL keep none when a reason leaves in doubt who signs it: a name that could not be read, a heading or a number that is missing, printed twice or different in the two columns, or words of another amendment that may stand under it; nor when names stand on both sides of a place that was not read. The page SHALL show the names with the reason, and they SHALL be joined to persons as those of any other amendment.

#### Scenario: A quotation mark that decides only the wording
- **WHEN** an amendment is not read because a quotation mark closes what nothing opened, and two names are printed under its justification
- **THEN** the two names are its signature lines, and nothing of its text is stored

#### Scenario: A number is missing on the sheet
- **WHEN** a sheet goes from amendment 1 to amendment 3
- **THEN** amendment 1 is not read and has no signature line

### Requirement: A list of changes needs no target line
Where both columns print directly under the heading "De volgende wijzigingen aanbrengen:" and "Apporter les modifications suivantes:", that line SHALL be the amendment's instruction and the amendment SHALL be read without a target line, as each point of the list names its own. An order that points to an article the sheet does not name ("In hetzelfde artikel ...") SHALL NOT be read so.

#### Scenario: Changes to several requests of a resolution
- **WHEN** the heading is followed by the order, "1° vóór verzoek 1 ..." and "2° na punt 4 ..."
- **THEN** the amendment is read, with the order and its points as instructions and no target
