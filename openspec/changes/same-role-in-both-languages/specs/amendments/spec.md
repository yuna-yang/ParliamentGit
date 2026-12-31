## ADDED Requirements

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
