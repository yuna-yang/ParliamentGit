## MODIFIED Requirements

### Requirement: A committee report is read for its discussion of the articles and its vote sentences
The system SHALL read from a stored committee report the reading its first page names (first, second, or none when it names neither or both), its parts under Roman numerals in capitals, the passages of the parts headed as the article-by-article discussion or as a voting part, and the sentences that print a vote of the committee on an article, an amendment, the text or another thing voted on, kept as printed with what they name first.

Part headings SHALL be recognised from the components of the title in Dutch or French: the discussion of the articles ("artikelsgewijze" or "artikelgewijze bespreking", "bespreking van de artikelen", with or without the votes, joined by "en" or a dash; a bare "bespreking en stemmingen"); the votes ("stemmingen"); and a voting part of another object, a title that opens with a word for discussion or vote and names a vote, or the meeting under article 82.1 of the Rules. A numeral MAY stand without its dash only before a recognised title, so initials of a name never open a part. Two headings with the same numeral within three blocks SHALL be one part. Article headings in a voting part of another object SHALL follow no established numbering.

A vote sentence SHALL start (after a connector or an item label) with what is voted on, or with the verb after such a connector, and state adoption, rejection, withdrawal or approval of it. A sentence with a modal verb or a condition before the participle, a clause between the verb and the participle, or the statement only inside quotation marks, SHALL NOT be a vote sentence. A past tense SHALL count only with a printed count or a vote by name, without a year and without a mention of another reading or of the plenary. The committee's opinion on a part of a bill, printed with its count ("De commissie brengt ... een gunstig advies uit"), SHALL be a vote sentence.

Outside the discussion and the voting parts, a sentence SHALL be kept only when it prints a result of the vote (unanimity, a count, a vote by name) or a withdrawal of numbered amendments, and is not quoted; it SHALL be stored under the part it stands in, or, before the first heading, under a part without a heading, and under no article.

Sentences SHALL be read in the stretches between article headings, so that a vote printed before a heading in the same block is kept under the passage that holds it. The discussion SHALL end at the rapporteur's signature or at the heading of an annex or a note of the legal service; article headings behind it SHALL be counted and not read. A report that prints article headings and no part headed as their discussion SHALL be stored as refused. A report SHALL count as read when passages or vote sentences are stored and nothing was left unread. No result SHALL be derived from a vote sentence and none SHALL be joined to an amendment or a member.

#### Scenario: Votes under an article
- **WHEN** "Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding." stands under "Art. 2"
- **THEN** the sentence is stored as printed, under the passage of article 2, naming an article

#### Scenario: The whole text
- **WHEN** "Het gehele wetsontwerp wordt aangenomen met 10 tegen 4 stemmen." stands after "* * *"
- **THEN** it is stored under no article

#### Scenario: A vote before a heading in the same block
- **WHEN** a block prints "Artikel 2 wordt eenparig aangenomen.", then "Art. 3", then "Artikel 3 wordt eenparig aangenomen."
- **THEN** both sentences are stored, the first under the passage of article 2 and the second under that of article 3

#### Scenario: A resolution voted on request by request
- **WHEN** a report's votes stand under "III. — BESPREKING VAN DE CONSIDERANSEN EN HET VERZOEKEND GEDEELTE EN STEMMINGEN" and print "Considerans A wordt eenparig aangenomen."
- **THEN** the sentence is stored under that part, under no article, and the report counts as read

#### Scenario: A sentence of the general discussion
- **WHEN** the general discussion prints "Il est dès lors impératif que le texte soumis soit adopté."
- **THEN** it is stored nowhere and leaves no note

#### Scenario: A vote printed in the introduction
- **WHEN** the introduction prints "De amendementen nrs. 1 tot 6 worden ingetrokken en vervangen door de amendementen nrs. 7 tot 12."
- **THEN** the sentence is stored under the introduction, under no article

#### Scenario: Initials
- **WHEN** a block opens with "V. PEETERS"
- **THEN** it opens no part

#### Scenario: Votes under another heading
- **WHEN** a report prints no article heading and its votes stand under "III. — BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN EN DE VERZOEKEN"
- **THEN** that part is a voting part, its vote sentences are stored under no article, and the reading counts as read

## ADDED Requirements

### Requirement: Committee reports read article numbers with dots
In a committee report, and in no other document, the system SHALL take as an article heading a heading whose number has dots, with a book number in Roman figures or not ("Art. 2.11", "Art. XIV.1"), with or without the title of the article behind it ("Art. 9.1.2. Definities"); such numbers SHALL be ordered and linked apart from whole numbers.

#### Scenario: A bill that writes a code
- **WHEN** a report's discussion prints "Art. 1.11 en 1.12" and "Art. 2.11"
- **THEN** a passage is stored under each heading, with the numbers "1.11", "1.12" and "2.11"

#### Scenario: The main documents
- **WHEN** a paragraph of a bill opens with "Art. 2.11"
- **THEN** the reader of main documents takes no article heading from it

### Requirement: The Discussion page lists every stored vote sentence
The Discussion page of a dossier SHALL list the parts that hold vote sentences and are neither the discussion of the articles nor the votes, and their sentences among those printed under no article heading.

#### Scenario: A vote in the introduction
- **WHEN** a report's only vote outside its discussion stands in the introductory statement
- **THEN** the page lists the sentence under the votes printed under no article heading, with the part it stands in
