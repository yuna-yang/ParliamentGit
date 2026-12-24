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
A government bill's text SHALL start at its first article or first division and end with its last article in each language. The royal formula and the King's "Gegeven te" line SHALL NOT be part of the text, also when the document prints them in one block with the first or the last article.

#### Scenario: Government bill
- **WHEN** a government bill prints a preliminary draft with its own "Artikel 1" before the heading "WETSONTWERP" and the royal formula
- **THEN** the version starts at the first article after the royal formula and ends before "Gegeven te Brussel"

#### Scenario: Closing line run into the last article
- **WHEN** the last article and "Gegeven te Brussel, ..." are one block in Dutch and "Donné à Bruxelles, ..." follows the last French article
- **THEN** the version holds the last article in both languages and neither closing line

### Requirement: Dates, signatures and closing lines end a text
A members' bill or resolution SHALL end before the date and signatures that close it, and what is printed after the signatures SHALL be left out. An adopted text SHALL end before its closing "Brussel, <date>" line.

#### Scenario: Notes after the signatures
- **WHEN** footnotes are printed after the signatures of a members' bill
- **THEN** the version ends with the last article

### Requirement: Annexes are left out
The version found in an adopted text SHALL end where its annexes start, as the version found in a bill ends before the King's signature and the annexes after it.

#### Scenario: Annex to an adopted text
- **WHEN** an adopted text prints "BIJLAGE BIJ HET WETSONTWERP" after its last article
- **THEN** the version ends with the last article

### Requirement: A missing mark means no version
The system SHALL store no version for a document when a mark is not found, the kind of main document is not handled, the located text exceeds the block limit, or most of its blocks have no determinable language. The reason SHALL be given, with the document, in the text step's log line for that document and in the output and log of the command that rebuilds versions.

#### Scenario: Budget
- **WHEN** the adopted text of a budget consists mostly of tables
- **THEN** no version is stored for it and the reason says so

#### Scenario: Heading only on the cover
- **WHEN** the heading appears only on the first page
- **THEN** no version is stored for the document

### Requirement: A statement of identity becomes a pointer
When an adopted text prints no text of its own but says it is the same as another document's, naming exactly one other document of the same dossier, the system SHALL store a pointer to that document's version with the sentence's block as evidence. It SHALL store nothing when the sentence names no document, several, itself, a document of another dossier, or a document in which no version was found.

#### Scenario: Plenary text identical to the committee's
- **WHEN** document 004 says its text "is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)" and a version was found in 003
- **THEN** 004 is stored as the same text as 003, citing that sentence

### Requirement: Versions are named from the words on the cover
A detected version SHALL be named in the site's language from the words printed on the document's first page (adopted in committee, in plenary, at second reading, submitted for royal assent, sent to the Senate), with the document number. Words that cannot be read SHALL give the plain name "Adopted text", never a copy of the misread line.

#### Scenario: Cover line with doubled letters
- **WHEN** the cover line is extracted as "ddoooorr ddee ccoommmmiissssiiee"
- **THEN** the version's name does not contain those letters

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
