## MODIFIED Requirements

### Requirement: One record per printed amendment
For every document the dossier page lists as an amendment sheet and whose text was imported, the system SHALL store each numbered amendment with its number, the sponsor wording of each language as printed, and its parts per language (the lines printed in brackets under the heading, provision targeted, amending instruction, proposed text, justification, footnotes), each part carrying the anchor of the text block it was read from, and the signature lines as printed. A minister's title and the name printed under it SHALL be stored as one signature line, whether the two stand in one paragraph, in two paragraphs, or under the last sentence of a paragraph; a signature line SHALL NOT be stored as part of the justification. Names that close a paragraph SHALL be stored as signature lines of the amendment that paragraph ends in: when a heading stands in the paragraph, the amendment that heading starts, and not the one printed before it. Names printed between a heading and its target SHALL be stored as signature lines of the amendment that heading starts. Every name line that closes a paragraph SHALL be a signature line, whatever their number. A name line whose bracket is misprinted, or whose name has an elided particle, SHALL be stored as printed as a signature line when its label is one the same sheet prints correctly with another name, or when it stands between two name lines, and SHALL NOT be one otherwise. A line that ends a sentence, and a name line under an unfinished sentence of the same paragraph, SHALL NOT be a signature line. An amendment whose text keeps a line that ends on the name of a group the sheet prints behind another name, and reads like a signature, SHALL be marked as not read, with that line in the reason; so SHALL one whose text goes on under its names in the same column, footnotes apart. A heading SHALL be a line that starts with a capital N, a number and who tables the amendment: behind "van" or "de", or without either when a title ("mevrouw", "MM.") or a name followed by "et consorts" or "c.s." comes next. A line that starts with "nr." or "n°" in lower case is a citation and SHALL NOT be a heading; an amendment in which a target line follows within three lines of such a line SHALL be marked as not read. The language of a part SHALL follow from the running text of its column on the sheet, in either column order, and from the heading ("Nr. N van" Dutch, "N° N de" French) only when that text does not tell two languages apart; the heading SHALL be stored as printed, also when it stands in the other language, and the amendment SHALL then be read only when the text under that heading is in the language of the column. When two headings side by side print different numbers, each of the two amendments SHALL be marked as not read, with the other number in the reason, except one that has been read under headings of its own before. A German column beside the Dutch and French ones SHALL NOT be read, and the sheet SHALL have a note that says so. When the sheet prints under a heading that the amendment amends another amendment, that number SHALL be stored.

#### Scenario: Sheet with two amendments
- **WHEN** a sheet prints amendment 1 and amendment 2 by different members
- **THEN** two amendments are stored, each with its own sponsor and text in French and Dutch

#### Scenario: Dutch in the left column
- **WHEN** a sheet of legislature 56 prints Dutch left and French right
- **THEN** each part is stored under the language its column is written in

#### Scenario: Sub-amendment
- **WHEN** the line under a heading reads "(subamendement op amendement nr. 3)" and its French counterpart says the same
- **THEN** the line is stored as printed in both languages and the amendment records that it amends amendment 3

#### Scenario: Short amendment in one paragraph under the justification of another
- **WHEN** amendment 21 is printed as one paragraph, from its heading to the two names that sign it, right under the justification and signature lines of amendment 20
- **THEN** the two names are signature lines of amendment 21, and amendment 20 keeps only its own

#### Scenario: Minister's name in a paragraph of its own
- **WHEN** a government amendment ends with the paragraph "De eerste minister," followed by a paragraph holding only the minister's name
- **THEN** the amendment's signature line is the title with the name, and the name is not part of the justification

#### Scenario: Ten names, one of them misprinted
- **WHEN** a paragraph under a justification holds ten name lines, the last of which is "Aurore Tourneur (Les Engagés" and another amendment of the sheet is signed "(Les Engagés)"
- **THEN** the amendment has ten signature lines, each as printed, and its justification holds none of them

#### Scenario: Last words of a sentence that end on a bracket
- **WHEN** a justification ends with the lines "... de Koninklijke Academie voor" and "Geneeskunde van België (KAGB)."
- **THEN** both lines are part of the justification and no signature line is stored

#### Scenario: A name the text would keep
- **WHEN** the last line of a proposed text lacks its closing mark and is followed by "Ann Tester (N-VA)"
- **THEN** the amendment is not read, and the reason names the line

#### Scenario: A heading in the other language
- **WHEN** both columns print "N° 99 de M. Tester" over a Dutch text on the left and a French text on the right
- **THEN** amendment 99 is stored with a Dutch and a French text, and both headings as printed

#### Scenario: A heading without a preposition
- **WHEN** the Dutch column prints "Nr. 1 mevrouw Tester c.s."
- **THEN** it is the Dutch heading of amendment 1, tabled by "mevrouw Tester c.s."

#### Scenario: A citation at the start of a line
- **WHEN** a line of a justification reads "nr. 6 van mevrouw Tester, dat terecht tot doel had"
- **THEN** the line is part of the justification

#### Scenario: Two numbers side by side
- **WHEN** "Nr. 48 van de heer Tester" stands beside a second "N° 47 de M. Tester"
- **THEN** amendment 47 is read from its own two headings, and amendment 48 is not read because the heading beside it prints number 47

### Requirement: Withdrawal is recorded as printed and never shown as rejection
A withdrawal marker in an amendment heading ("(ingetrokken)", "(retiré)", "(retrait)") SHALL be stored as printed. The reader SHALL describe such an amendment as withdrawn and not voted on, and SHALL NOT describe it as rejected.

#### Scenario: Marker in the heading
- **WHEN** a heading ends with "(retiré)" and its Dutch counterpart with "(ingetrokken)"
- **THEN** both markers are stored and the page says the amendment was withdrawn by its sponsor
