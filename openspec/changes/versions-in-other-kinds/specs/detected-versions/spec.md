## ADDED Requirements

### Requirement: Other kinds of main document have a text too
The system SHALL locate the text of a proposal to change the Rules of the Chamber, to set up a committee of inquiry or to revise the Constitution by the rule of members' bills, under the heading that kind prints ("VOORSTEL", "VOORSTEL VAN VERKLARING", "VOORSTEL TOT HERZIENING"); of a budget by the rule of government bills; and of a bill sent by the Senate by the rule of adopted texts.

#### Scenario: A proposal to change the Rules
- **WHEN** the document prints an explanatory text, then "VOORSTEL", "Artikel 1", two articles, a date and signatures
- **THEN** the version runs from "Artikel 1" to the last article's text

#### Scenario: A bill sent by the Senate
- **WHEN** the document prints no heading behind its cover, two articles and "Brussel, 20 juni 2025"
- **THEN** the version holds the two articles and is named "Text sent by the Senate"

#### Scenario: A second text behind the signatures
- **WHEN** the heading "VOORSTEL" is printed again behind the date and signatures that close the proposal
- **THEN** the version is the text before those signatures

### Requirement: A report that opens a dossier can hold the text discussed
In a report that is the main document, the system SHALL take as the version the text under "Basistekst voor de bespreking", from behind the address to the Chamber to the heading of the report's next section, and name it the base text of the discussion. A report without that heading SHALL have no version.

#### Scenario: Heading, title and address in one block
- **WHEN** one block prints the heading, the title and "De Kamer van volksvertegenwoordigers,"
- **THEN** the version starts at the next paragraph

#### Scenario: A report of hearings
- **WHEN** the report prints no such heading
- **THEN** no version is stored and the reason says so

### Requirement: The tables of a budget are an annex
A heading that opens with TABEL or TABLEAU in capitals SHALL start an annex, unless the next article of the bill follows it. The heading of a part directly above it, with nothing between, SHALL belong to the annex.

#### Scenario: Tables under the heading of a part
- **WHEN** an adopted budget prints "EERSTE DEEL" and "TABEL GEVOEGD BIJ DE WET" behind its last article
- **THEN** the version ends with the last article

#### Scenario: A table put into another act
- **WHEN** article 3 replaces a table and prints the new one under "TABEL 1", and article 4 follows
- **THEN** the table and article 4 belong to the text

#### Scenario: A table named in a sentence
- **WHEN** a paragraph reads "Tabel 1 van dezelfde wet wordt vervangen."
- **THEN** it belongs to the text

### Requirement: Every refusal has a code
When no version is found, the system SHALL give beside the sentence for the reader one code out of a fixed list, and SHALL refuse a code outside that list.

#### Scenario: A pointer that names no document
- **WHEN** a document says its text is another's without naming exactly one of its dossier
- **THEN** the code is `ambiguous-pointer`

## MODIFIED Requirements

### Requirement: Dates, signatures and closing lines end a text
A members' bill or resolution SHALL end before the date and signatures that close it, also when they are printed in one block with the last article, and what is printed after the signatures SHALL be left out. An adopted text SHALL end before its closing "Brussel, <date>" line.

#### Scenario: Notes after the signatures
- **WHEN** footnotes are printed after the signatures of a members' bill
- **THEN** the version ends with the last article

#### Scenario: Signatures in the block of the last article
- **WHEN** the last block reads "Art. 4 Deze wet treedt in werking op 1 september 2025. 28 mei 2025 Ann Example (cd&v)"
- **THEN** the version's last paragraph ends with "1 september 2025."

#### Scenario: The French paragraph behind the Dutch date
- **WHEN** a members' bill prints its last Dutch paragraph, the Dutch date, the last French paragraph, the French date and the signatures
- **THEN** the version ends with the French paragraph

### Requirement: A missing mark means no version
The system SHALL store no version for a document when a mark is not found, the kind of main document is not handled, most of the located blocks have no determinable language, or the text exceeds the block limit and more than a tenth of its blocks have none. The reason SHALL be given, with the document, in the text step's log line for that document and in the output and log of the command that rebuilds versions.

#### Scenario: A text that is mostly tables
- **WHEN** the located text consists mostly of tables without a heading that would make them an annex
- **THEN** no version is stored for the document and the reason says so

#### Scenario: Heading only on the cover
- **WHEN** the heading appears only on the first page
- **THEN** no version is stored for the document

#### Scenario: A very long bill
- **WHEN** an adopted text runs over 4,600 blocks of articles, nearly all in Dutch or French
- **THEN** its version is stored
