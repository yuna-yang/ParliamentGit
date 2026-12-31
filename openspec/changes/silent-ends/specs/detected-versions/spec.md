## MODIFIED Requirements

### Requirement: A report that opens a dossier can hold the text discussed
In a report that is the main document, the system SHALL take as the version the text under "Basistekst voor de bespreking", from behind the address to the Chamber to the heading of the section numbered right after the one that prints the text, in capitals or not, and name it the base text of the discussion. When another section or none follows, or the heading is not printed, no version SHALL be stored and the reason SHALL say so.

#### Scenario: Heading, title and address in one block
- **WHEN** one block prints the heading, the title and "De Kamer van volksvertegenwoordigers,"
- **THEN** the version starts at the next paragraph

#### Scenario: A report of hearings
- **WHEN** the report prints no such heading
- **THEN** no version is stored and the reason says so

#### Scenario: The next section in small letters
- **WHEN** the text stands in section I and "II. — Algemene bespreking" follows it
- **THEN** the version ends before that heading

#### Scenario: The next section is not read
- **WHEN** the text stands in section I and the first section heading behind it is "III. — STEMMINGEN"
- **THEN** no version is stored

### Requirement: Misprinted signatures are signatures
Right under the date of a members' bill, a block with one name per line SHALL be read as its signatures when every line is a name with at least one bracket and at least one line is a name with its party in brackets. Under a date printed in both languages, a block of names of persons SHALL be read as signatures also without parties or brackets. A dating line SHALL be read with a full stop or a comma behind the year.

#### Scenario: A missing bracket
- **WHEN** the names under a bill are "Ann Example (cd&v)" and "Bea Sample (cd&v"
- **THEN** the version ends before the date above them

#### Scenario: No party
- **WHEN** "8 juni 2026" and "8 juin 2026" stand above "Ann Example", and a table follows
- **THEN** the version ends before the dates

## ADDED Requirements

### Requirement: A second text ends the first
Behind a members' text that opens under its own heading, the heading of another text or of an annex that opens a later page SHALL end the text, also when its signatures were not read.

#### Scenario: A regulation annexed to a proposal
- **WHEN** a proposal to change the Rules is followed on a new page by "VOORSTEL" and the regulation it annexes
- **THEN** the version is the first proposal
