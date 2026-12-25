## MODIFIED Requirements

### Requirement: A government bill runs from its first article to its last
A government bill's text, also of a special law, SHALL start at its first article or first division and end with its last article in each language. The royal formula and the King's closing line SHALL NOT be part of the text, also when the document prints them in one block with the first or the last article, or prints the formula in two blocks.

#### Scenario: Government bill
- **WHEN** a government bill prints a preliminary draft with its own "Artikel 1" before the heading "WETSONTWERP" and the royal formula
- **THEN** the version starts at the first article after the royal formula and ends before "Gegeven te Brussel"

#### Scenario: Closing line run into the last article
- **WHEN** the last article and "Gegeven te Brussel, ..." are one block in Dutch and "Donné à Bruxelles, ..." follows the last French article
- **THEN** the version holds the last article in both languages and neither closing line

#### Scenario: French closing line several blocks on
- **WHEN** the Dutch last article ends with "Gegeven te Brussel, 1 maart 2026" and two French paragraphs stand before "Donné à Bruxelles, le 1er mars 2026."
- **THEN** the version holds both French paragraphs and neither closing line

### Requirement: Dates, signatures and closing lines end a text
A members' bill or resolution SHALL end before the date and signatures that close it, also when they are printed in one block with the last article, and what is printed after the signatures SHALL be left out. An adopted text SHALL end before its closing "Brussel, <date>" line.

#### Scenario: Notes after the signatures
- **WHEN** footnotes are printed after the signatures of a members' bill
- **THEN** the version ends with the last article

#### Scenario: Signatures in the block of the last article
- **WHEN** the last block reads "Art. 4 Deze wet treedt in werking op 1 september 2025. 28 mei 2025 Ann Example (cd&v)"
- **THEN** the version's last paragraph ends with "1 september 2025."

### Requirement: Annexes are left out
The version found in an adopted text SHALL end where its annexes start, as the version found in a bill ends before the King's signature and the annexes after it. An annex starts at a heading "Bijlage" or "Annexe" in any letter case, alone, numbered or followed by "bij" or "au", at "Gezien om gevoegd te worden", or at a cooperation agreement printed after the text.

#### Scenario: Annex to an adopted text
- **WHEN** an adopted text prints "BIJLAGE BIJ HET WETSONTWERP" after its last article
- **THEN** the version ends with the last article

#### Scenario: Heading in ordinary case
- **WHEN** an adopted text prints a block "Bijlage" and lists after its last article
- **THEN** the version ends with the last article

### Requirement: A statement of identity becomes a pointer
When an adopted text prints no text of its own but says it is the same as another document's, naming exactly one other document of the same dossier, the system SHALL store a pointer to that document's version with the sentence's block as evidence. It SHALL store nothing when the sentence names no document, several, itself, a document of another dossier, a document in which no version was found, or pages that hold only part of that version.

#### Scenario: Plenary text identical to the committee's
- **WHEN** document 004 says its text "is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)" and a version was found in 003
- **THEN** 004 is stored as the same text as 003, citing that sentence

#### Scenario: Only some pages
- **WHEN** a document says its text is the same as "DOC 56 1378/037, blz. 36-54" and the version found in 037 runs from page 3 to page 89
- **THEN** no version is stored for it and the reason names the pages

### Requirement: Versions are named from the words on the cover
A detected version SHALL be named in the site's language from the words on the first page, also when spread over several blocks (text or articles adopted; in committee or plenary; at first or second reading; submitted for royal assent or sent to the Senate), with the document number. The list of the dossier's documents SHALL NOT be read as the name. Unreadable words SHALL give a plain name by the kind of document, never a copy of the misread line.

#### Scenario: Cover line with doubled letters
- **WHEN** the cover line is extracted as "ddoooorr ddee ccoommmmiissssiiee"
- **THEN** the version's name does not contain those letters

#### Scenario: One block per line
- **WHEN** the cover prints "Tekst aangenomen", "door de plenaire vergadering", "en aan de Koning", "ter bekrachtiging voorgelegd" as separate blocks with the French ones in between
- **THEN** the version is named "Text adopted in plenary, submitted for royal assent"

## ADDED Requirements

### Requirement: The King's closing line is told from an article
The King's closing line SHALL be recognised as "Gegeven te" or "Donné à" with a place, a comma and a full date, as "Gedaan te" or "Fait à", or as place and date alone when the King's name follows or when they are a sentence of their own at the end of the last article. Words of an article SHALL NOT be cut: text is removed only in the last blocks of a bill's version, never in an adopted text.

#### Scenario: Article that gives assent
- **WHEN** an article reads "Assentiment est donné à l'Accord de coopération du 4 avril 2024 entre l'État fédéral et la Région."
- **THEN** the article is kept whole

### Requirement: A document holding part of a bill is not a version
The system SHALL store no version for a document whose cover says it holds only some articles of the bill, and SHALL give the article numbers as the reason. Of the documents that hold a bill split by the committee, only the first SHALL become a version; the reason for the others SHALL name it.

#### Scenario: One committee's articles of a programme law
- **WHEN** the cover of a document of adopted articles prints "(art. 65 tot 74)"
- **THEN** no version is stored and the reason reads "holds only articles 65 to 74 of the bill"

### Requirement: The two languages of a version are of like length
The system SHALL store no version when the Dutch and the French text found differ by more than a fifth, and by more than three, in number of paragraphs, and SHALL give both numbers as the reason.

#### Scenario: One column cut short
- **WHEN** the text found holds 15 French paragraphs and 3 Dutch ones
- **THEN** no version is stored and the reason gives both numbers
