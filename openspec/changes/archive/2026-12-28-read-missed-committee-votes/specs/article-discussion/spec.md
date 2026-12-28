## MODIFIED Requirements

### Requirement: A committee report is read for its discussion of the articles and its vote sentences
The system SHALL read from a stored committee report the reading its first page names (first, second, or none when it names neither or both), its parts under Roman numerals in capitals, the passages of the parts headed as the article-by-article discussion or as a voting part, and the sentences that print a vote of the committee on an article, an amendment, the text or another thing voted on, kept as printed with what they name first.

Part headings SHALL be recognised from the components of the title in Dutch or French: the discussion of the articles ("artikelsgewijze" or "artikelgewijze bespreking", "bespreking van de artikelen", with or without the votes, joined by "en" or a dash; a bare "bespreking en stemmingen"); the votes ("stemmingen"); and a voting part of another object, a title that opens with a word for discussion or vote and names a vote, or the meeting under article 82.1 of the Rules. A numeral MAY stand without its dash only before a recognised title, so initials of a name never open a part. Two headings with the same numeral within three blocks SHALL be one part. Article headings in a voting part of another object SHALL follow no established numbering. Within a part headed as a discussion that is not itself recognised as the article-by-article discussion, a lettered subdivision of replies or questions (its title opens with "Antwoord", "Replie", "Vragen", "Réponse", "Réplique" or "Question", as in "B. Antwoorden van de minister") that prints article headings and is closed by the next lettered heading SHALL be a part of the article-by-article discussion of its own; one that no lettered heading closes SHALL be left as it was and its headings counted as not read.

A vote sentence in the passive SHALL start (after a connector or an item label) with what is voted on, or with the verb after such a connector, and state adoption, rejection, withdrawal or approval of it. A sentence with a modal verb or a condition before the participle, a clause between the verb and the participle, or the statement only inside quotation marks, SHALL NOT be a vote sentence; except that in a sentence about an amendment that prints its result, which describes the amendment at length before its verb, a clause counts only between the last verb and the participle, and a modal verb or a condition only from 30 characters before that verb. A past tense SHALL count only with a printed count or a vote by name, without a year and without a mention of another reading or of the plenary. The committee's opinion on a part of a bill, printed with its count ("De commissie brengt ... een gunstig advies uit"), SHALL be a vote sentence.

Beside the passive form, the following SHALL be vote sentences, and nothing else: a withdrawal of numbered amendments that the report states in another sentence (the mover withdraws, decides or announces to withdraw, announces the withdrawal, or answers that the amendment is withdrawn), never a wish, a question, a condition, a negation, a future, or what is said of another meeting, body or reading; the committee's own decision in the active voice on a request, a proposal, a list or a minister's position, with the committee as subject and a printed result, never on a report, a bill or an article, and never reported as somebody's words; a further request ("Een tweede verzoek ... werd verworpen met 10 stemmen tegen 3.") with its count; and, in a discussion or voting part, a sentence that prints the verb and the count but lacks its participle. A word of the closed list of results that the stored text letter-spaces SHALL be read as that word. A sentence that the end of a block leaves open SHALL be read on in the next blocks of its language, and the joined sentence SHALL be kept only when it reads as a vote sentence; one that already states its result and count SHALL be read on only where the next block continues the count.

Outside the discussion and the voting parts, a sentence SHALL be kept only when it prints a result of the vote (unanimity, a count, a vote by name) or a withdrawal of numbered amendments, and is not quoted; it SHALL be stored under the part it stands in, or, before the first heading, under a part without a heading, and under no article.

Sentences SHALL be read in the stretches between article headings, so that a vote printed before a heading in the same block is kept under the passage that holds it. The discussion SHALL end at the rapporteur's signature or at the heading of an annex or a note of the legal service; article headings behind it SHALL be counted and not read. A report that prints article headings and no part headed as their discussion SHALL be stored as refused. A report SHALL count as read when passages or vote sentences are stored and nothing was left unread. A report with no part headed as its discussion or votes, whose stored sentences include no printed result on the whole ("het geheel", "l'ensemble") and no opinion of the committee on a part of a bill (only withdrawals, votes on requests such as a hearing, or votes on single amendments or articles), SHALL count as read in part and SHALL keep its note under "Not read". No result SHALL be derived from a vote sentence and none SHALL be joined to an amendment or a member.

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

#### Scenario: A voting heading that is not recognised
- **WHEN** a report prints no recognised voting part and the only sentence stored is a withdrawal of amendments, or the rejection of a request for a hearing, in its general discussion
- **THEN** the report counts as read in part and "Not read" says that no part is headed as the discussion or the votes

#### Scenario: Initials
- **WHEN** a block opens with "V. PEETERS"
- **THEN** it opens no part

#### Scenario: A result printed without its verb's usual subject
- **WHEN** a voting part prints "De uitslag van de naamstemming is dezelfde voor de artikelen 80 tot 84"
- **THEN** the sentence is stored as a vote sentence that names an article

#### Scenario: Votes under another heading
- **WHEN** a report prints no article heading and its votes stand under "III. — BESPREKING VAN EN STEMMING OVER DE CONSIDERANSEN EN DE VERZOEKEN"
- **THEN** that part is a voting part, its vote sentences are stored under no article, and the reading counts as read

#### Scenario: A sentence cut by the end of a block
- **WHEN** a Dutch block ends on "Amendement nr. 2 wordt aangenomen met 10 stemmen", a French block follows, and the next Dutch block is "tegen 3."
- **THEN** one sentence "Amendement nr. 2 wordt aangenomen met 10 stemmen tegen 3." is stored

#### Scenario: A withdrawal said in another sentence
- **WHEN** a report prints "De heer Tester trekt vervolgens zijn amendement nr. 4 in."
- **THEN** it is stored as a vote sentence that names an amendment

#### Scenario: A wish to withdraw
- **WHEN** a report prints "De heer Tester wenst amendement nr. 4 in te trekken."
- **THEN** it is stored nowhere

#### Scenario: The committee in the active voice
- **WHEN** a voting part prints "De commissie verwerpt het verzoek met 10 tegen 3 stemmen."
- **THEN** it is stored as a vote sentence

#### Scenario: Approval of the report
- **WHEN** a report prints "De commissie heeft het verslag goedgekeurd met 12 stemmen."
- **THEN** it is stored nowhere

#### Scenario: Replies inside the general discussion
- **WHEN** the general discussion prints article headings under "B. Antwoorden van de minister", closed by "C. Replieken van de leden"
- **THEN** the passages under those headings are stored as article-by-article discussion and the report counts as read
