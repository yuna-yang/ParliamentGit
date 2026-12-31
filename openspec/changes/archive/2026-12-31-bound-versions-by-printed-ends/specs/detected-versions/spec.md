## ADDED Requirements

### Requirement: The dossier's title tells which of two bills is meant
When a document prints several bills under numbered headings ("WETSONTWERP (I)", "WETSONTWERP (II)"), the version SHALL be the bill under whose number the first page prints every word of the dossier's title. It SHALL be none when the title fits no bill or several.

#### Scenario: One file for two dossiers
- **WHEN** a document holds bills (I) and (II), and the dossier's title is the one the cover prints under (II)
- **THEN** the version is the text between the second heading "WETSONTWERP (II)" and the closing line after it

### Requirement: A misprinted first heading belongs to the text
A block in the other language directly before the start that is one word in capitals and the number one SHALL belong to the text, also when the word is misprinted.

#### Scenario: A letter missing
- **WHEN** "HOOFSTUK 1" stands before "CHAPITRE 1ER"
- **THEN** the version starts at "HOOFSTUK 1"

### Requirement: The promulgation formula is not the bill's text
The King's words "Kondigen deze wet af" and "Promulguons la présente loi" before his closing line SHALL be left out of the version.

#### Scenario: Formula before the closing line
- **WHEN** a government bill prints the formula in both languages between its last article and "Gegeven te Brussel"
- **THEN** the version ends with the last article

### Requirement: What the bill prints behind the King's line is no part of an adopted text
An adopted text SHALL end where a paragraph that the main document prints behind the King's closing line follows the last paragraph of the bill as introduced. A paragraph of fewer than 30 characters SHALL count only when a longer one follows it within three paragraphs as it does there. The bill's last paragraphs themselves SHALL never end the text.

#### Scenario: The last paragraph printed again
- **WHEN** the main document prints the bill's last paragraph again behind the King's line, in a coordinated text
- **THEN** the adopted text keeps that paragraph in both languages

#### Scenario: Tables without a heading
- **WHEN** an adopted text prints the bill's last article unchanged and behind it the first table that document 001 prints after the King's signature
- **THEN** the version ends with the article

#### Scenario: An article added in committee
- **WHEN** a new article follows the bill's last article
- **THEN** the version holds the new article

## MODIFIED Requirements

### Requirement: Annexes are left out
The version found in an adopted text SHALL end where its annexes start, as the version found in a bill ends before the King's signature and the annexes after it. An annex starts at one of these headings:
- "Bijlage" or "Annexe" in any letter case, alone, numbered or followed by "bij" or "au", and "Gezien om gevoegd te worden";
- a cooperation agreement: "Samenwerkingsakkoord tussen", the same with its date, or the word in capitals alone in its block;
- "TABELLEN" or "TABLEAUX" in capitals alone in its block (the tables of a general accounts bill).

The name of an agreement directly under the number of a division is the title of that division and SHALL start no annex.

#### Scenario: A chapter named after an agreement
- **WHEN** "HOOFDSTUK 2" is followed by "Samenwerkingsakkoord van 13 februari 2024 tussen ..." and "Art. 2"
- **THEN** the version goes on with article 2

#### Scenario: Annex to an adopted text
- **WHEN** an adopted text prints "BIJLAGE BIJ HET WETSONTWERP" after its last article
- **THEN** the version ends with the last article

#### Scenario: The tables of an accounts bill
- **WHEN** an adopted text prints the blocks "TABELLEN" and "TABLEAUX" after its last article, with tables of figures behind them
- **THEN** the version ends with the last article

#### Scenario: Heading in ordinary case
- **WHEN** an adopted text prints a block "Bijlage" and lists after its last article
- **THEN** the version ends with the last article

#### Scenario: An agreement under its own title
- **WHEN** an adopted text prints "SAMENWERKINGSAKKOORD ACCORD DE COOPERATION" in one block after its last article
- **THEN** the version ends with the last article

### Requirement: A missing mark means no version
The system SHALL store no version for a document when a mark is not found, the kind of main document is not handled, most of the located blocks have no determinable language, or the text exceeds the block limit and more than a tenth of its blocks have none. The reason SHALL be given, with the document, in the text step's log line for that document and in the output and log of the command that rebuilds versions.

#### Scenario: Budget
- **WHEN** the adopted text of a budget consists mostly of tables
- **THEN** no version is stored for it and the reason says so

#### Scenario: Heading only on the cover
- **WHEN** the heading appears only on the first page
- **THEN** no version is stored for the document

#### Scenario: A very long bill
- **WHEN** an adopted text runs over 4,600 blocks of articles, nearly all in Dutch or French
- **THEN** its version is stored

### Requirement: The King's closing line is told from an article
The King's closing line SHALL be recognised as "Gegeven te" or "Donné à" with a place, a comma and a full date, as "Gedaan te" or "Fait à", or as place and date alone when the King's name follows or when they are a sentence of their own at the end of the last article. "Gegeven te" or "Donné à" SHALL need neither the comma nor a complete year when the line has its block to itself and the place is one word. Words of an article SHALL NOT be cut: text is removed only in the last blocks of a bill's version, never in an adopted text.

#### Scenario: Article that gives assent
- **WHEN** an article reads "Assentiment est donné à l'Accord de coopération du 4 avril 2024 entre l'État fédéral et la Région."
- **THEN** the article is kept whole

#### Scenario: No comma
- **WHEN** a block reads "Gegeven te Brussel 18 januari 2026,"
- **THEN** the version ends before it

### Requirement: A document holding part of a bill is not a version
The system SHALL store no version for a document whose cover says it holds only some articles of the bill, nor for the second and later documents of a bill split by the committee. The reason SHALL give every range of article numbers the cover prints, or name the document taken as the one that continues the bill. Where the text of such a document stands SHALL be stored apart, with what its cover says it holds; the dossier page SHALL say so, and no page SHALL compare or count it as a version.

#### Scenario: One committee's articles of a programme law
- **WHEN** the cover of a document of adopted articles prints "(art. 65 tot 74)" and its text opens with "TITEL 3"
- **THEN** no version is stored, the reason reads "holds only articles 65 to 74 of the bill", and the bounds from "TITEL 3" to the last article are kept

#### Scenario: Only a statement
- **WHEN** such a document prints no article and says its text is that of pages of another document
- **THEN** nothing is stored for it
