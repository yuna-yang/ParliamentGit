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
A heading that opens with TABEL or TABLEAU in capitals SHALL start an annex. The heading of a part directly above it, with nothing between, SHALL belong to the annex.

#### Scenario: Tables under the heading of a part
- **WHEN** an adopted budget prints "EERSTE DEEL" and "TABEL GEVOEGD BIJ DE WET" behind its last article
- **THEN** the version ends with the last article

#### Scenario: A table named in a sentence
- **WHEN** a paragraph reads "Tabel 1 van dezelfde wet wordt vervangen."
- **THEN** it belongs to the text

### Requirement: Every refusal has a code
When no version is found, the system SHALL give beside the sentence for the reader one code out of a fixed list, and SHALL refuse a code outside that list.

#### Scenario: A pointer that names no document
- **WHEN** a document says its text is another's without naming exactly one of its dossier
- **THEN** the code is `ambiguous-pointer`
