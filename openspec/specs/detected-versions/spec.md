# detected-versions Specification

## Purpose
TBD - created by archiving change add-detected-versions. Update Purpose after archive.

## Requirements

### Requirement: The bill's text is located from printed marks
For a dossier without editor-declared versions, the system SHALL locate the bill's text in a members' bill, a government bill and a proposed resolution from the heading that opens it after the first page, and in an adopted text from the first article, first division or address to the Chamber after the first page. The address to the Chamber, a fixed formula, SHALL NOT be part of the text.

#### Scenario: Members' bill
- **WHEN** a members' bill prints its explanatory text, then the heading "WETSVOORSTEL", "Artikel 1" and two articles, a date and signatures
- **THEN** the version runs from "Artikel 1" to the last article's text

#### Scenario: Heading words printed again later
- **WHEN** a government bill prints the word "Wetsontwerp" again in a table after the King's signature
- **THEN** the version is the text between the heading before the "Gegeven te" line and that line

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

#### Scenario: The French paragraph behind the Dutch date
- **WHEN** a members' bill prints its last Dutch paragraph, the Dutch date, the last French paragraph, the French date and the signatures
- **THEN** the version ends with the French paragraph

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
- **WHEN** the text located in an adopted budget consists mostly of tables, without a heading that would make them an annex
- **THEN** no version is stored for the document and the reason says so

#### Scenario: Heading only on the cover
- **WHEN** the heading appears only on the first page
- **THEN** no version is stored for the document

#### Scenario: A very long bill
- **WHEN** an adopted text runs over 4,600 blocks of articles, nearly all in Dutch or French
- **THEN** its version is stored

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

### Requirement: Detected versions are marked and never override an editor
A version found by software SHALL record that it was detected and by which finder version. The system SHALL NOT create, replace or remove versions of a dossier that has editor-declared versions or a case file, also when the case file arrives between the check and the write. An import from a case file SHALL replace detected versions by the declared ones.

#### Scenario: Dossier with a case file
- **WHEN** detection is run on a dossier whose versions an editor declared
- **THEN** its versions are unchanged

### Requirement: Detected versions follow the stored texts
Detected versions SHALL be rebuilt when the bulk text step stores a text of the dossier, when the dossier's page is refreshed in bulk, and by a command that makes no request.

#### Scenario: New finder version
- **WHEN** the command is run for a legislature after the finder changed
- **THEN** the versions of every bulk dossier with texts are rebuilt and a count of dossiers with two or more versions and of each refusal reason is printed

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

### Requirement: The two languages of a version are of like length
The system SHALL store no version when the Dutch and the French text found differ by more than a fifth, and by more than three, in number of paragraphs, and SHALL give both numbers as the reason.

#### Scenario: One column cut short
- **WHEN** the text found holds 15 French paragraphs and 3 Dutch ones
- **THEN** no version is stored and the reason gives both numbers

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
In a report that is the main document, the system SHALL take as the version the text under "Basistekst voor de bespreking", from behind the address to the Chamber to the heading of the section numbered right after the one that prints the text, in capitals or not, and name it the base text of the discussion. When another section or none follows, the heading is not printed, or the requests go on behind it, no version SHALL be stored and the reason SHALL say so.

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

### Requirement: Misprinted signatures are signatures
Right under the date of a members' bill, a block with one name per line SHALL be read as its signatures when every line is a name with at least one bracket and at least one line is a name with its party in brackets. Under a date printed in both languages, a block of names of persons SHALL be read as signatures also without parties or brackets, when nothing but names follows on that page, unless the numbering of the text goes on behind it. A dating line SHALL be read with a full stop or a comma behind the year.

#### Scenario: A missing bracket
- **WHEN** the names under a bill are "Ann Example (cd&v)" and "Bea Sample (cd&v"
- **THEN** the version ends before the date above them

#### Scenario: No party
- **WHEN** "8 juni 2026" and "8 juin 2026" stand above "Ann Example", and a table follows
- **THEN** the version ends before the dates

### Requirement: A dating line inside the stored range is no text
Where the date of one language is stored before the last paragraph of the other, the version's text in each language SHALL leave that line out, in every page, comparison, count and download that gives the text.

#### Scenario: Columns stored one behind the other
- **WHEN** the last page is stored as the Dutch article, "2 september 2024", the French article and "2 septembre 2024"
- **THEN** the Dutch text ends with the Dutch article and the French text with the French one

### Requirement: A second text ends the first
Behind a members' text that opens under its own heading, the heading of another text or of an annex that opens a later page SHALL end the text, also when its signatures were not read. It SHALL NOT end the text when the numbering of its articles, recitals or requests goes on behind it, nor when an annex without a text of its own stands before the signatures.

#### Scenario: A regulation annexed to a proposal
- **WHEN** a proposal to change the Rules is followed on a new page by "VOORSTEL" and the regulation it annexes
- **THEN** the version is the first proposal

#### Scenario: An annex inside the text
- **WHEN** "BIJLAGE 1" opens a page behind article 2 and article 3 follows it
- **THEN** the annex and article 3 belong to the version
