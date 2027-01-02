# amendments Specification

## Purpose
TBD - created by archiving change add-amendments-and-review. Update Purpose after archive.

## Requirements

### Requirement: One record per printed amendment
For every document the dossier page lists as an amendment sheet and whose text was imported, the system SHALL store each numbered amendment with its number, the sponsor wording of each language as printed, and its parts per language (the lines printed in brackets under the heading, provision targeted, amending instruction, proposed text, a proposal annexed to the amendment, justification, footnotes), each part carrying the anchor of the text block it was read from, and the signature lines as printed. A minister's title and the name printed under it SHALL be stored as one signature line, whether the two stand in one paragraph, in two paragraphs, or under the last sentence of a paragraph; a signature line SHALL NOT be stored as part of the justification. Names that close a paragraph SHALL be stored as signature lines of the amendment that paragraph ends in: when a heading stands in the paragraph, the amendment that heading starts, and not the one printed before it. Names printed between a heading and its target SHALL be stored as signature lines of the amendment that heading starts. Every name line that closes a paragraph SHALL be a signature line, whatever their number. A name line whose bracket is misprinted, or whose name has an elided particle, SHALL be stored as printed as a signature line when its label is one the same sheet prints correctly with another name, or when it stands between two name lines, and SHALL NOT be one otherwise. A line that ends a sentence, and a name line under an unfinished sentence of the same paragraph, SHALL NOT be a signature line. An amendment whose text keeps a line that ends on the name of a group the sheet prints behind another name, and reads like a signature, SHALL be marked as not read, with that line in the reason; so SHALL one whose text goes on under its names in the same column on the same page, footnotes apart. A heading SHALL be a line that starts with a capital N, a number and who tables the amendment: behind "van" or "de", or without either when a title ("mevrouw", "MM.") or a name followed by "et consorts" or "c.s." comes next. A line that starts with "nr." or "n°" in lower case is a citation and SHALL NOT be a heading; an amendment in which a target line follows within three lines of such a line SHALL be marked as not read. The language of a part SHALL follow from the running text of its column on the sheet, in either column order, and from the heading ("Nr. N van" Dutch, "N° N de" French) only when that text does not tell two languages apart; the heading SHALL be stored as printed, also when it stands in the other language, and the amendment SHALL then be read only when the text under that heading is in the language of the column. When two headings side by side print different numbers, each of the two amendments SHALL be marked as not read, with the other number in the reason, except one that has been read under headings of its own before. A German column beside the Dutch and French ones SHALL NOT be read, and the sheet SHALL have a note that says so. When the sheet prints under a heading that the amendment amends another amendment, that number SHALL be stored.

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

### Requirement: Narrow sponsor link
For a sheet of a case file, a sponsor named in a heading SHALL be linked to an author listed for that sheet only when exactly one listed author's family name equals the printed name; otherwise no link SHALL be made and a review item SHALL be opened. For a sheet read by software no link to a listed author SHALL be made: a sponsor is stored as the name the heading prints, and the pages and the data SHALL give the heading and the signature lines as printed and SHALL NOT join a name to a listed author or a political group. After `match_names`, a printed name of such a sheet MAY be shown joined to a person of the legislature's roster, by the rules of the person lookup and with the words "matched by software, not checked by an editor", and every name not joined SHALL be shown as printed with the reason. A heading that names the government names no member. The page SHALL print the heading and the signature lines as printed and SHALL add no party to a name.

#### Scenario: Name not among the listed authors
- **WHEN** the heading of a sheet of a case file names a member the dossier page does not list for the sheet
- **THEN** the amendment is stored without a link and a review item names the sponsor

#### Scenario: Sheet read by software whose dossier page lists the author with a group
- **WHEN** a sheet read by software is headed "Nr. 1 van de heer Tester" and the dossier page lists "Cor, Tester" with a group as author of the sheet
- **THEN** the sponsor is stored as "Tester" without a link to the listed author, and the amendments page and the JSON list show the heading and the signature lines as printed and not that group

#### Scenario: Government amendment
- **WHEN** the heading reads "Nr. 2 van de regering"
- **THEN** no sponsor is stored and the page shows the heading and the minister's signature line as printed, joined to no member

#### Scenario: Signature line joined to a person
- **WHEN** the names were matched and a signature line prints "Cor Van Tester (Groep A)", the name of exactly one person of the legislature
- **THEN** the line is shown as printed, followed by a link to that person's page and the words "matched by software, not checked by an editor"

### Requirement: Tabling is not voting
The amendments page SHALL state that tabling an amendment does not show how anyone voted, and SHALL NOT use wording that attributes support or opposition.

#### Scenario: Page wording
- **WHEN** a reader opens the amendments page
- **THEN** the statement is shown and no sponsor is described as supporting or opposing anything

### Requirement: Amendment expectations
The case check SHALL verify amendments declared in the manifest (document, number, and optionally sponsor, withdrawal marker, target and a passage of the proposed text) and report every mismatch.

#### Scenario: Wrong passage
- **WHEN** the expected passage is not in the proposed text
- **THEN** the check fails naming the amendment

### Requirement: The page says who read the amendments and lists what was not read
For a dossier whose amendments were read by software the amendments page SHALL state that, with the reader's version, that no editor checked them and that a paragraph may stand under the wrong heading, and SHALL mark each amendment as read by software. Each amendment SHALL link to the official PDF of its sheet. The page SHALL list every amendment that was not read with its heading as printed, the reason and the official PDF; every sheet from which no amendment could be read, with the reason; every note on a sheet; and every listed sheet whose text is not stored. It SHALL say how many sheets are listed and how many amendments were read and not read.

#### Scenario: Sheet read in part
- **WHEN** a sheet has five amendments read and one not read
- **THEN** five amendments are shown as printed, and the sixth is listed under "Not read" with its reason and a link to the official PDF, without any of its text

#### Scenario: Sheet not imported yet
- **WHEN** a dossier lists a sheet whose text is not stored
- **THEN** the page says so and links to the official PDF

#### Scenario: Case-file dossier
- **WHEN** the amendments of a dossier were read for a case file
- **THEN** the software notice is not shown

### Requirement: An amendment with an unread passage is not read
An amendment of which a column is open when a not-text block is met SHALL be marked as not read, with the reason and the block's anchor. A not-text block before the first amendment heading SHALL be noted for the sheet. A not-text block of a page margin is a header or footer and SHALL be left out, as a readable one is.

#### Scenario: A coded paragraph in the proposed text
- **WHEN** a not-text block stands between the lines of an amendment
- **THEN** the amendment is listed as not read and none of the reason is part of its text

### Requirement: What an amendment is about
The provision an amendment targets SHALL be stored as the sheet prints it on lines of its own under the heading, also when it runs over several lines. When the sheet prints no target, the amendment SHALL be read only when the paragraph under the heading says what to do and names the provision, or is the order of a list of changes that name theirs; no target SHALL then be stored. Any other line there SHALL make the amendment not read, with that line in the reason.

#### Scenario: Target in the plural
- **WHEN** the line under the heading is "Verzoeken 5 tot en met 8"
- **THEN** it is stored as the target

#### Scenario: Instruction that opens like a target
- **WHEN** the paragraph under the heading is "Verzoek 1 vervangen door:"
- **THEN** it is stored as the instruction, and the amendment has no target

#### Scenario: Instruction that names no article
- **WHEN** the paragraph under the heading is "Het eerste lid vervangen door “een”."
- **THEN** the amendment is not read

#### Scenario: Under a heading that names the amendment it amends
- **WHEN** that heading is followed by "De woorden “een” vervangen door “twee”."
- **THEN** the amendment is read without a target: the provision is the amendment it amends

### Requirement: The later parts of an amendment
The head of a later part that continues the letter or number of the part before it SHALL be stored as a target too, and SHALL end wording whose quotation mark was never closed, with a note. Inside such wording only an article by its number counts, and only when an instruction follows; otherwise the amendment SHALL not be read. Outside wording, an article alone on a line SHALL be a target as well.

#### Scenario: Second part behind a mark that never closes
- **WHEN** the wording of part "A: Art. 3" lacks its closing mark and the line "B: Art. 5" follows
- **THEN** that line is a target and the paragraph after it an instruction

#### Scenario: A lettered list inside the wording
- **WHEN** wording that is still open goes on with "B. Hoofdstuk twee"
- **THEN** that line stays proposed wording

### Requirement: The page shows an amendment in printed order
The amendments page SHALL show targets, instructions and proposed wording in the order the sheet prints them.

#### Scenario: An amendment in two parts
- **WHEN** an amendment prints "A: Art. 3" with its instruction and "B: Art. 5" with its own
- **THEN** the page shows each instruction under its own article

### Requirement: Proposed wording is told from the instruction by both columns
Proposed wording SHALL be told from the instruction by the quotation marks of the sheet. When the marks of a column do not pair, or run on over the next instruction, that column SHALL be divided as the other only when each paragraph stands beside one of the other column, the other column's division has no fault by its own marks and announcements, and the misprinted column can take it. The text SHALL stay as printed.

#### Scenario: A mark turned round
- **WHEN** the Dutch wording opens with ” and the French one beside it with “
- **THEN** both paragraphs are stored as proposed wording, as printed

### Requirement: Where no column is certain
When neither column can lend its division, the division SHALL follow from the announcements, the items of the lists and the closing marks, and SHALL be used only when both columns give the same. When they do not, the amendment SHALL not be read, with the reason.

#### Scenario: Both columns lack the closing mark behind item a)
- **WHEN** both columns announce item "b)" behind wording that ends on the closing mark of a quoted word
- **THEN** item "b)" is an instruction, as item "a)" is

#### Scenario: The other column is not certain
- **WHEN** the Dutch mark is turned round and the French wording is never closed
- **THEN** the amendment is not read, and the reason names the place of the mark

#### Scenario: Announced wording is missing
- **WHEN** an instruction ends on "vervangen als volgt:" and no proposed wording is found after it
- **THEN** the amendment is not read, with the place of that instruction in the reason

#### Scenario: Changes in quotation marks
- **WHEN** an instruction ends on "de volgende wijzigingen aanbrengen:" and the changes stand in quotation marks
- **THEN** the amendment is not read

### Requirement: A settled misprint is told on the amendment
An amendment whose division was settled in this way SHALL carry a note that names the column, what is misprinted, the place of the paragraph concerned, and what the division was taken from. The amendments page, the JSON and the amendments dataset SHALL give it with the amendment. It SHALL not make the sheet count as read in part.

#### Scenario: Division taken from the French column
- **WHEN** the Dutch mark of amendment 1 is turned round and the French column settles it
- **THEN** the amendment shows a note that names the Dutch column, the place of the mark and the French column, and the sheet is read in full

### Requirement: Notes at the foot of the page
A paragraph that opens with a number SHALL be stored as a footnote when the other column prints a paragraph with the same number beside it and that number is set against a word or mark, and not against a unit ("m2"), in the text before it, and no other text of the amendment follows on that page.

#### Scenario: Note under the wording
- **WHEN** the wording ends on "van de EU1;”" and both columns then print a paragraph "1 ..."
- **THEN** that paragraph is a footnote, and neither instruction nor wording

### Requirement: Lines in capitals
A line in capitals SHALL be read as a heading only when it opens its paragraph, when the lines above it in the paragraph are in capitals or the line above it ends a sentence, or when a new sentence stands directly under it; the heading of a justification SHALL be one wherever it stands. A heading in capitals that the reader does not know SHALL make the amendment not read. The heading of the justification of either language SHALL be known over either column.

#### Scenario: A justification under an unfinished line
- **WHEN** one paragraph reads "Dit artikel weglaten", "VERANTWOORDING", "Omdat het beter is."
- **THEN** the first line is the instruction and the last the justification

#### Scenario: A heading the reader does not know
- **WHEN** the paragraph "ALGEMENE BESCHOUWING" stands under the instruction
- **THEN** the amendment is not read, with that line in the reason

### Requirement: Capitals that are no heading
Other capitals that go on with a sentence SHALL belong to that sentence, and other capitals inside quotation marks SHALL be proposed wording.

#### Scenario: The name of a ministry in an instruction
- **WHEN** an instruction reads "Sectie 14 – FOD" over the line "BUITENLANDSE ZAKEN,"
- **THEN** both lines are part of the instruction

#### Scenario: A chapter title in quotation marks
- **WHEN** the instruction is followed by "“HOOFDSTUK 2. EEN”"
- **THEN** the line is proposed wording

### Requirement: A proposal annexed to an amendment
The text under "Bijlage bij amendement nr. N" or "Annexe à l'amendement n° N" SHALL be stored in a role of its own, `annex`, when N is the number of the amendment, up to the heading of the justification that follows the proposal. Numbered changes that stand directly over that heading in both columns, with the same numbers and beginning above 1, SHALL be instructions of the amendment. An amendment whose annexed proposal has no line "VOORSTEL" or "PROPOSITION" SHALL be marked as not read.

#### Scenario: A proposal to revise an article
- **WHEN** an amendment is followed by "Bijlage bij amendement nr. 2", a title, an explanation, "VOORSTEL", its text and "VERANTWOORDING"
- **THEN** everything from the first of these lines to the last line of the proposal is the annex, and the text under "VERANTWOORDING" the justification

#### Scenario: The last change of the amendment behind the proposal
- **WHEN** "3° in bijlage VI, het eerste lid doen vervallen." stands between the proposal and "VERANTWOORDING", and its French counterpart beside it
- **THEN** both are instructions; a list "1° ...", "2° ..." there belongs to the proposal

#### Scenario: Annexes to all amendments
- **WHEN** the sheet prints "Bijlagen bij het geheel van de amendementen" behind its last amendment
- **THEN** nothing from there on is stored in an amendment, and the sheet has a note that says so

### Requirement: What is printed with an amendment and was not read
A table, or text across both columns, in the justification SHALL be left out of the amendment, and so SHALL everything that begins on a later page behind its names. The amendment SHALL then carry a note with the anchor of the first paragraph left out, on the page, in the JSON and in `amendments.csv`, and its sheet SHALL count as read in part. In the instruction or the proposed wording a table SHALL make the amendment not read.

#### Scenario: A table in the justification
- **WHEN** a table stands between two paragraphs of the justification
- **THEN** the amendment is read with both paragraphs, and its note names the place of the table

#### Scenario: An opinion behind the names
- **WHEN** the names close an amendment and the next page opens with "ADVIES VAN DE RAAD VAN STATE"
- **THEN** no part of the opinion is stored in the amendment, and its note names the place where the opinion begins

### Requirement: The rows of a table
A row of a table that is left out and stands in two columns, between rows that show the table, SHALL be left out with it. A paragraph that ends a sentence SHALL NOT be such a row.

#### Scenario: A row that reaches over the middle
- **WHEN** a row of a bilingual table stands in two columns above a row in three
- **THEN** neither row is part of the justification

### Requirement: What is never left out silently
A line that names a group in brackets SHALL never be left out, names that go on over the page SHALL be signature lines, one column alone that goes on over the page SHALL be justification, and a later page that opens like another amendment SHALL make the amendment not read. An amendment whose instruction puts in place an annex printed behind the names SHALL be marked as not read.

#### Scenario: Names over the page
- **WHEN** the names stand on one page and "An Mock (PS)" on the next
- **THEN** both are signature lines

#### Scenario: The wording is the annex
- **WHEN** the instruction reads "vervangen door de bijgevoegde bijlage" and the annex stands behind the names
- **THEN** the amendment is not read, and the reason names the instruction

### Requirement: Two columns in one paragraph
A paragraph across the page that holds the lines of the two columns in turn SHALL be divided into them only when the two halves are the same words, or when the words of one half prove Dutch or French and those of the other do not prove the same language. Names at its end SHALL be signature lines. Otherwise the paragraph SHALL not be divided.

#### Scenario: Short justifications side by side
- **WHEN** a paragraph reads "VERANTWOORDING", "JUSTIFICATION", "Zie amendement nr. 2.", "Voir l'amendement n° 2."
- **THEN** each language has its own justification

#### Scenario: Lines that prove nothing
- **WHEN** a paragraph across the page reads "Begroting 2026", "Krediet 100" where the instruction stands
- **THEN** the amendment is not read

#### Scenario: One column has more lines
- **WHEN** such a paragraph goes on with two Dutch lines after its last French one
- **THEN** it is not divided

### Requirement: A paragraph has one role in both languages
Two paragraphs side by side SHALL have the same role. Where one column prints quoted words on a line of their own and the other runs them on, they SHALL be proposed wording in both when a colon announces them and they close the paragraph, and part of the instruction in both where the other column announces none. Any other pair SHALL refuse the amendment. When only one language has proposed wording, a note SHALL say so.

#### Scenario: The wording runs on in one column
- **WHEN** the Dutch column prints "aanvullen met de volgende zin: “De bestanden ...”" in one paragraph and the French prints the sentence on a new line
- **THEN** the sentence is proposed wording in both languages

#### Scenario: Words to delete
- **WHEN** the French column prints "supprimer la phrase rédigée comme suit:" with the phrase on a new line and the Dutch "de zin luidende “...” weglaten"
- **THEN** both paragraphs are instructions, with the quoted phrase in them

### Requirement: A footnote is one in both languages
A note at the foot of the page whose number stands apart in one column and in the line of the note in the other SHALL be a footnote in both. Two paragraphs side by side in a justification, or below its signatures, that open with the same number SHALL be footnotes when both are set in the small letters of a note.

#### Scenario: The number is set apart in French only
- **WHEN** the Dutch column prints "1 AVG: ..." and the French a separate "1" beside "RGPD: ..."
- **THEN** both are stored as footnotes

#### Scenario: A note below the signatures
- **WHEN** both columns print "1 DOC 55 3434/002." in small letters under the names
- **THEN** both are footnotes, and a paragraph "6 uur en 24 uur ..." in the letters of the text stays in the justification

### Requirement: A table begins at its header row
A table left out of a justification SHALL begin at its header row and take every cell of its rows, and the note SHALL give the first words left out and call it a table only when it has cells. A line that announces the table SHALL stay.

#### Scenario: A header whose cells stand in from the edge
- **WHEN** the row over the first table row prints "Aspect" and "Datamining", in from the edges of the columns and not alike
- **THEN** that row is left out with the table and the note names its place

### Requirement: What was left out is told to a reader and to a machine
The API and the CSV SHALL say for each amendment whether something the sheet prints with it is not in its parts (`incomplete`): it was not read, or a table, an annex or annexes to all amendments were left out. The note on an annex SHALL name each document in it that opens a page with its title, and the last page.

#### Scenario: Two opinions behind the names
- **WHEN** the sheet prints an opinion on page 34 and another on page 57 behind the names of amendment 23
- **THEN** the note names both with their places, and `incomplete` is true while `not_read` is empty

### Requirement: The number of a note stands before its own note
Where the notes of a page print their numbers in a column of their own, each number SHALL be stored before the line of the notes it stands level with, also when several notes are stored as one paragraph. A number whose line already opens with the same one SHALL stand alone. Neither the order of the numbers nor how many there are SHALL decide.

#### Scenario: Three notes stored as one paragraph
- **WHEN** the French column prints 1, 2 and 3 apart, level with lines 1, 6 and 11 of one paragraph of notes
- **THEN** the footnote holds "1 ", "2 " and "3 " before those lines and nothing else is changed

#### Scenario: As many numbers as paragraphs, and not one to one
- **WHEN** note 2 is stored as two paragraphs, and note 3 is the last line of the second
- **THEN** 2 stands before the first paragraph and 3 before that last line, and the second paragraph does not open with 3

### Requirement: A number whose note is not shown by its place stands alone
When a number is level with no line of the notes beside it, or with the same line as another number, or when the lines of a paragraph of those notes do not stand as far apart as those of a note, every number of that column beside those notes SHALL be stored as a footnote of its own and be joined to no note.

#### Scenario: A number between two lines
- **WHEN** a number stands level with no line of the notes beside it
- **THEN** every number of that column is a footnote of its own beside the notes, and no note gets one
