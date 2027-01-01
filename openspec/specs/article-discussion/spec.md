# article-discussion Specification

## Purpose
Show beside a changed paragraph what the Chamber's own documents print under its article number (the commentary on the articles, the opinion of the Council of State, the committee report), tied by the printed heading alone and only in the numbering of the version it speaks of; read committee reports in bulk; list and count everything that is not shown or not read; and never say that a passage is the reason for a change.

## Requirements

### Requirement: The printed parts of a main document are marked from its headings
The system SHALL mark the parts of the stored main document of a bill (memorandum, commentary on the articles, preliminary draft, impact analysis, opinion of the Council of State, the bill, coordination tables, annex) from the headings printed after its first page, in Dutch and in French, by a deterministic reader that states its version. A heading of the memorandum, the commentary, the opinion, the bill or an annex SHALL open a part only when printed in capitals. A heading of the preliminary draft not printed in capitals SHALL open a part only when the line that says it was submitted to the Council of State stands with it: in the heading itself, or as the first line or two of one of the next three blocks. The opinion SHALL also be opened by the name of the Council of State's section with "ADVIES" or "AVIS" and its number; an "ADVIES NR." that does not name the Council of State SHALL open no opinion. Once the bill is marked, its words inside a coordination or concordance table SHALL open no second bill, unless they are numbered ("WETSONTWERP (II)") or the King's name follows. A part SHALL be opened by a block that is one of those headings and nothing else; and the preliminary draft also by a block whose first line is its heading in capitals ("VOORONTWERP VAN WET", "AVANT-PROJET DE LOI", with or without a number) followed at once by the line that says it was submitted to the Council of State ("onderworpen aan het advies van de Raad van State", "soumis à l'avis du Conseil d'État"), on one line or wrapped over two, whatever stands under those lines; only those lines SHALL be stored as the heading of the part. A document in which no known heading is printed SHALL be stored as refused with the reason. Article headings printed in the general part of the memorandum, outside a part headed as the commentary, SHALL be counted and noted as not read, and the reading SHALL then count as read in part. Every reading SHALL be stored with origin "software".

#### Scenario: Government bill
- **WHEN** a main document prints the memorandum, the commentary, the preliminary draft, the opinion and the bill under their headings in both languages
- **THEN** five parts are marked in that order, each with its headings in both languages

#### Scenario: The cover and a sub-heading in lower case
- **WHEN** the first page prints "WETSONTWERP" and the opinion prints "Memorie van toelichting" in lower case
- **THEN** neither opens a part

#### Scenario: Article headings in the memorandum
- **WHEN** a members' bill prints "Art. 2" and "Art. 3" in its explanation with no commentary heading above them
- **THEN** nothing under them is stored as a passage and the reading notes 2 article headings not read

#### Scenario: The draft's heading with its title in the same block
- **WHEN** a block prints "VOORONTWERP VAN WET", "onderworpen aan het advies van de Raad van State" and then the title of the draft on its further lines
- **THEN** the preliminary draft starts at that block, the commentary ends before it, and the heading of the part does not hold the title

#### Scenario: The draft's heading in lower case with its submission line
- **WHEN** blocks print "Voorontwerp van wet", "Avant-projet de loi" and then "onderworpen aan het advies van de Raad van State"
- **THEN** the preliminary draft starts at the first of them

#### Scenario: The same words where no draft is headed
- **WHEN** "Voorontwerp van wet" in other letters than capitals is a sub-heading inside the opinion, a field value of the impact-analysis form or the subject line of an annexed note, and no submission line follows
- **THEN** it opens no part, and the part around it runs on

#### Scenario: The title of a draft without the submission line
- **WHEN** a block of an impact analysis or an annex starts with "VOORONTWERP VAN WET TOT OMZETTING" and prints no submission line after it
- **THEN** it opens no part

#### Scenario: The opinion under the name of the section
- **WHEN** a block prints "RAAD VAN STATE AFDELING WETGEVING" and "ADVIES 79.182/2-3 VAN 13 MEI 2026" (56K1593001)
- **THEN** the opinion starts there

#### Scenario: The columns of a concordance table
- **WHEN** a table behind the bill prints "WETSONTWERP" over the column of the bill's articles (56K1951001)
- **THEN** the table's part runs on and one bill is marked

#### Scenario: A second bill behind the coordinated text
- **WHEN** "WETSONTWERP (II)" stands behind the coordinated text of the first bill
- **THEN** a second bill is marked there

### Requirement: A passage is tied to an article by its printed heading alone
The system SHALL cut the commentary, the opinion, and the article-by-article discussion and the votes part of a committee report into passages at article headings that stand on a line of their own ("Art. 5", "Artikel 5", "Artikelen 5 tot 9", "Article 1er", "Art. 5 à 9", "Art. 4/1 (nieuw)", "Art. 8/1 et 8/2 (nouveaux)", "Art. 4 (nouveau) à art. 6 (nouveau)", "Art. 121/1er (nouveau)", "Enig artikel"). A passage SHALL run from its heading to the line before the next article heading of its language, a division heading, a line of asterisks or a title line of its language or of a block without a determined language. In an opinion of the Council of State a passage SHALL also end at a sub-heading the Council prints between or after its remarks on the articles, at a signature title and at a closing asterisk: a block of one asterisk at least 8.5 points high (a footnote mark at the foot of a page is a block of its own too, set smaller) or a line of one asterisk right above a signature title. Its sub-headings are those of the scope and the examination of a text ("Strekking van ...", "Onderzoek van ...", "Portée de ...", "Examen de ..."), of a draft ("Voorontwerp van wet", "Avant-projet de décret") or of the text of an agreement ("Tekst van het samenwerkingsakkoord", "Accord de coopération"), of general and closing remarks, linguistic remarks and annexes, the words "Algemeen", "Aanhef", "Opschrift", "Dispositief", "Inwerkingtreding" and their French forms, and a numbered chapter or section with its title; a sub-heading MAY carry "II." or "B." before it. A line is such a sub-heading only when it is at most 80 characters, does not end in ".", ":", ";", "?" or "!", and is the first line of a block of at most three short lines that ends no sentence, or is set in small capitals, or is a numbered chapter, section or title with its title; the last two count only at the start of a block or behind a line that ends a sentence or is a sub-heading (the stored text holds small capitals as capitals in or before lower-case words). It SHALL NOT be run on in lower case, except when it is such a numbered division, when the line below is itself a sub-heading in small capitals, or when it is a whole block in small capitals whose title wraps. A signature title ("De griffier,", "Le président,") starts with a capital and ends on its comma or is its whole block. None of this applies to a commentary or a committee report. A footnote printed at the foot of a page before the line that ends a passage stays inside it. A title line is a line that prints only "Opschrift", "OPSCHRIFT", "Intitulé" or "INTITULÉ", with or without "(nieuw)" or "(nouveau)" and a full stop, not left open by the line before it and not run on in lower case by the line after it: it heads what is said of the title of the text, which stands under no article. A list or a range in a heading MAY repeat "art.", "artikel" or "article" behind its joiner, in either initial case; the first word of a heading is capitalised. In a committee report, a heading whose line breaks off inside a note on the earlier number ("(vroeger ...", "(ancien ...") SHALL be read together with the next line when the two read as one heading. A heading MAY print a second number behind a second slash ("Art. 17/2/1"), a space before a slash, "Art" without its full stop before a number, the points or letters of an article that are taken by turns ("Art. 2, 1° en 2°", "Art. 4, a)", "Art. 3.1°"), which name no article of their own, and a note on the article of another act that the article writes or on its later number ("Art. 7 (artikel 197 van het koninklijk besluit)", "(dat artikel 3 wordt)"). A list of numbers whose line breaks off on a comma SHALL be read together with the next line when that line starts with a number and the two read as one heading. A heading with "§", or with a colon behind its number, SHALL NOT be taken, nor SHALL a line whose numbers beside points do not climb or that ends a range of points with a bare number ("Art. 5, 1° en 2", "Art. 4, 1° tot 6"). "er" behind the number that follows a slash is part of the number as printed and SHALL NOT be part of its key. The article numbers of a passage SHALL be those its heading prints, in one spelling; a range of whole numbers SHALL be the numbers it spans, and a range between numbers that are not whole SHALL be its two ends, marked as such. A number inside a sentence SHALL NOT be a heading, and no passage SHALL be tied to an article by its wording.

#### Scenario: A range
- **WHEN** a heading prints "Artikelen 5 tot 9"
- **THEN** the passage is tied to articles 5, 6, 7, 8 and 9

#### Scenario: A reference in a sentence
- **WHEN** a line "Art. 6" stands between a line that ends with a comma and a line that starts in lower case
- **THEN** it opens no passage

#### Scenario: A French heading of new articles
- **WHEN** a report prints "Art. 8/1 et 8/2 (nouveaux)" after the passage of article 8
- **THEN** a passage of its own is stored under "8/1" and "8/2", and what follows the heading is not under article 8

#### Scenario: The title of the text after the last article
- **WHEN** a report prints "Opschrift" and "Intitulé" after the discussion of article 108, followed by a withdrawal of an amendment to the title
- **THEN** the passages of article 108 end before those lines and the withdrawal is stored under no article

#### Scenario: A wrapped sentence that starts a line with the word
- **WHEN** a line prints "opschrift van die afdeling."
- **THEN** it ends no passage

#### Scenario: The word repeated in a range
- **WHEN** a report prints "Art. 4 (nouveau) à art. 6 (nouveau)"
- **THEN** a passage is stored under articles 4, 5 and 6

#### Scenario: "1er" behind a slash
- **WHEN** a heading prints "Art. 1er/1 et art. 1er/2 (nouveaux)"
- **THEN** the passage is tied to "1/1" and "1/2"

#### Scenario: A heading broken inside its bracket
- **WHEN** a report prints "Art. 126 (vroeger art. 100) en art. 127 (vroeger" with "art. 101)" on the next line
- **THEN** a passage is stored under "126" and "127", and no vote sentence of it begins with "art. 101)"

#### Scenario: A sentence that names two articles
- **WHEN** a line prints "artikel 93 en artikel 107." after a line of a sentence
- **THEN** it opens no passage

#### Scenario: The points of an article
- **WHEN** a commentary prints "Art. 32, 1° en 2°, en 33, 2°"
- **THEN** a passage is stored under "32" and "33", and under no article "1" or "2"

#### Scenario: A list over two lines
- **WHEN** a line prints "Art. 10, 11, 11bis," and the next "12 en 13"
- **THEN** one heading is read with the five numbers, and the passage starts at its first line

#### Scenario: The articles of an agreement
- **WHEN** a commentary prints "Art. 1, § 1" or "Artikel 1:"
- **THEN** no article heading is taken from that line

#### Scenario: A sub-heading in the middle of a block
- **WHEN** a block of an opinion prints a remark under "Artikel 20", then "onderzoek Van de Voorontwerpen Van wet en Van decreet" and further remarks
- **THEN** the passage of article 20 ends before that line

#### Scenario: The signatures after the last article
- **WHEN** an opinion prints "De griffier," and "De voorzitter," after its last remark
- **THEN** the last passages end before those lines

#### Scenario: A footnote mark at the foot of a page
- **WHEN** a page of an opinion ends its column with a footnote whose mark "*" is stored as a block of its own
- **THEN** the passage runs on over it

#### Scenario: A division title that wraps
- **WHEN** an opinion prints "Afdeling 9 – wijziging van de wet van 22 april 2019 inzake de" after a finished sentence, the title running on in lower case
- **THEN** the passage before ends at that line

#### Scenario: The same words in a sentence
- **WHEN** a paragraph of an opinion wraps so that one of its lines starts with "voorontwerp van wet"
- **THEN** the passage runs on

### Requirement: A passage stands beside a change only in the numbering it speaks of
The system SHALL store for each part whose article numbers its passages follow: the commentary those of the bill printed in its document, when the document prints one commentary and one bill and the commentary is not about the articles of an agreement that the bill approves; the opinion those of the preliminary draft, except as below; a plain committee report those of the dossier's single main document when it names the first reading or no reading and no adopted text precedes it, and those of the articles adopted at first reading when it names the second reading and the dossier page lists exactly one such document as the last adopted text before it. An opinion SHALL be shown beside no paragraph of the bill: equal numbers of articles do not establish that each article kept its number. Its reason SHALL say whether the document prints one draft, one opinion and one bill and whether the draft and the bill print the same number of articles in both languages, divided alike over their chapters; chapters printed in only one of the two SHALL count as divided differently, in Dutch and in French alike. Where article headings of an opinion stand under a sub-heading of its examination of an agreement ("Onderzoek van de overeenkomst", "Tekst van het samenwerkingsakkoord", "B. samenwerkingsakkoord", "Examen de l'accord de coopération"), each language read by its own sub-headings, the numbering of that opinion SHALL be stored as not established, saying how many of its passages stand there: their numbers are the agreement's. A later sub-heading of a draft or of a bill of assent returns to the draft's numbers; a sub-heading that names both a draft and an agreement does not. For the opinion and in every other case the numbering SHALL be stored as not established with the reason, and the passages SHALL be listed on the dossier's Discussion page, counted, and shown beside no change. The numbers of the draft SHALL never be translated into those of the bill.

The numbering of a commentary SHALL be stored as not established when its heading names no bill and names an agreement (an accord, a convention, a treaty, a protocol, a charter); and, when the title on the cover says that the bill gives assent to or approves an agreement, when its heading names no bill and a passage prints an article number higher than the last article of the bill's own text, or where that last article was not found. The bill's own text ends, in each language, with the block that prints the line it is given on ("Gegeven te", "Donné à"); what is printed behind it SHALL NOT be counted, and the lower count of the two languages SHALL be taken. A commentary whose heading names the bill SHALL follow the bill's numbering. A commentary of an approving bill that is headed in general words and prints no number beyond the bill's own articles SHALL follow the bill's numbering: that it is not about the first articles of the agreement is not established by this rule.

#### Scenario: A draft numbered otherwise
- **WHEN** the preliminary draft prints 5 articles and the bill 4
- **THEN** the opinion's passages are listed with that reason and stand beside no paragraph

#### Scenario: A draft and a bill of the same number of articles
- **WHEN** the preliminary draft and the bill both print 3 articles, divided alike over their chapters
- **THEN** the reason says so and that this does not establish that each article kept its number, and the passages stand beside no paragraph

#### Scenario: Chapters in one of the two only
- **WHEN** the preliminary draft prints its 7 articles in chapters and the bill prints none
- **THEN** the reason says that they divide them differently, and never "divided alike"

#### Scenario: A commentary headed as the agreement's
- **WHEN** the commentary is headed "TOELICHTING BIJ DE ARTIKELEN VAN HET SAMENWERKINGSAKKOORD"
- **THEN** its passages are listed with that reason and stand beside no paragraph

#### Scenario: A general heading over the articles of an agreement
- **WHEN** the cover says "houdende instemming met", the bill's own text ends at article 2 before "Gegeven te", an agreement is printed behind it, and the commentary headed "TOELICHTING BIJ DE ARTIKELEN" prints "Art. 52"
- **THEN** its passages are listed with that reason and stand beside no paragraph

#### Scenario: A general heading over the approving bill's own articles
- **WHEN** such a bill's commentary prints only "Artikel 1" and "Art. 2"
- **THEN** its passages follow the numbers of the bill

#### Scenario: Articles of a cooperation agreement in an opinion
- **WHEN** an opinion prints "Artikel 1" under "Tekst van het samenwerkingsakkoord"
- **THEN** the numbering of the opinion is not established, with that reason

#### Scenario: Back to the draft
- **WHEN** an opinion examines an agreement without article headings and then prints "Art. 3" under "Onderzoek van het voorontwerp"
- **THEN** the opinion's numbers are said to be those of the preliminary draft

### Requirement: The article a paragraph of a version stands under is one of the version's own
A paragraph of a version SHALL stand under the article whose heading opens it or the last paragraph before it that such a heading opens, but only a heading of the version's own articles. Of the headings that open paragraphs, the own articles SHALL be the run in the order a text numbers its articles (the next whole number, or a sub-number of the same article such as 5/1 or 5bis; at most 4 numbers ahead where headings were not seen) that leaves out the fewest headings and skips the fewest numbers; a heading left out of that run, such as an article that the text inserts into another act ("Art. 14/3" after "..., luidende:"), SHALL open no article. Where the run skips a number, the paragraphs after the opening of the article before it up to the next own heading SHALL stand under no article, because the heading in between was not seen. Where two headings print the same number, the paragraphs from the first up to the second SHALL stand under no article, because the numbers do not tell which is the text's own. A paragraph under no article SHALL get no passage beside it.

#### Scenario: An inserted article with its quotation mark on the paragraph before
- **WHEN** article 6 of a bill ends with "luidende:" and the next paragraphs are "“Afdeling 3", "Art. 14/3. De minister ...", followed by "Art. 7."
- **THEN** those paragraphs stand under article 6, and article 14/3 is named nowhere

#### Scenario: A quoted article with the number of the next article
- **WHEN** article 6 inserts an article 7 into another act and the text's own "Art. 7." follows
- **THEN** the paragraphs from the quoted "Art. 7." up to the text's own stand under no article

#### Scenario: A heading that was not read
- **WHEN** "Art 19" is printed without its full stop between articles 18 and 20
- **THEN** the paragraphs after the opening of article 18 up to article 20 stand under no article

#### Scenario: Second reading
- **WHEN** a report of the second reading follows document 002 "ARTIKELEN BIJ 1E STEMMING AANGENOMEN"
- **THEN** its passages follow the numbers of document 002

#### Scenario: Adopted text before a report that names no reading
- **WHEN** an adopted text precedes a report that names no second reading
- **THEN** the numbering of the report is not established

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

### Requirement: The committee reports are brought in by a bounded, resumable command
A command taking a legislature SHALL obtain the PDF of every document the dossier page lists as a committee report (VERSLAG, AANVULLEND VERSLAG) of the dossiers that have a comparison, through the bounded fetcher at its pace, from the archive when a copy is there, store its text and read it, one document per transaction, with a JSONL log line per report. `--dry-run` SHALL print how many reports are listed, up to date, to read without a request and to ask of the site, and how long that takes, and SHALL request and write nothing. A report up to date SHALL be skipped; a report whose stored text was read by an older reader SHALL be read again without a request. Dossiers with a case file SHALL NOT be touched. The command SHALL end with an error when a request failed, a file could not be read, or a report's discussion was refused or read in part.

#### Scenario: Second run
- **WHEN** the command runs again after a run that stored every report
- **THEN** it requests nothing and counts every report as up to date

#### Scenario: Refused discussion
- **WHEN** a report prints article headings under its general discussion only, in no closed lettered subdivision of replies or questions
- **THEN** it is stored as refused with the reason, nothing under those headings is stored, and the command ends with an error

### Requirement: Stored texts are read and the changed paragraphs counted by a command that asks nothing
A command taking a legislature SHALL read every stored main document of a bill and every stored committee report that the running readers have not read, without a request, and SHALL store for every dossier with two or more versions and each language how many paragraphs of the earliest version are reworded, moved or removed in the latest and how many of them have a passage shown beside them. A stored count SHALL be written again when the versions compared, the code that counts or a reading of the dossier changed; until then the coverage figures SHALL leave it out of their sums and count its comparison as waiting for the command. A legislature of which nothing is stored SHALL be refused.

#### Scenario: Counted
- **WHEN** the only reworded paragraph stands under article 2 and the commentary prints a passage under "Art. 2"
- **THEN** the count for that language is 1 of 1

### Requirement: A Discussion page per dossier and a page per passage
Each dossier SHALL have a Discussion page, linked from its tabs, that lists every stored passage by article number as printed, with its document, part, language, page of the official PDF and the vote sentences in it; says whose article numbers each part follows and which parts are listed only; lists the vote sentences that stand under no article; and lists what was not read (refused readings, notes, parts without article headings, texts not read yet, documents without stored text, and what is never read). Each passage SHALL have a page that prints it as stored, with the page of the official PDF. Both SHALL say that the passages were found by software and checked by no editor, and neither SHALL say that a passage is the reason for a change. Each article SHALL have a section with an id of its own ("4/1" and "41" are two).

#### Scenario: Passage page
- **WHEN** a reader opens the passage of the commentary under "Art. 2"
- **THEN** the page prints it up to the line before "Art. 3" and links to its page of the official PDF

### Requirement: The discussion is shown only when the owner switches it on
The passages and vote sentences SHALL be read and counted whatever the setting, and SHALL be shown only when the deployment sets `DISCUSSION_SHOWN=1`, which is off by default because the development plan has about 30 committee reports read by hand before anything of it is shown. With the setting off, the comparison SHALL show no line under a paragraph, the detail of a change no passage and no link to the Discussion page, the dossier's tabs no Discussion tab, and the Discussion page, the passage pages, the two files and the two JSON lists SHALL answer "not found"; the overview SHALL leave out the figures of the discussion, which the coverage command still prints.

#### Scenario: Default
- **WHEN** the setting is not given
- **THEN** /d/<code>/discussion/ answers "not found" and the comparison names no passage, while `read_discussion` still stores its counts

### Requirement: A rebuild of the committee reports from the archive only
With `--archive-only` the command that brings in the committee reports SHALL make no request. A report whose stored
text is current and whose reading is not SHALL be read again from that text, and a report whose last kept answer is a
PDF SHALL be read from the archive. A report that would need a request (no PDF kept for its address, a file listed
and not over the size limit) SHALL be counted as waiting for a run that may ask the site and SHALL be left as it is; a
report with no file or listed over the size limit SHALL be reported as such, not as waiting.
A waiting report SHALL NOT be logged, SHALL NOT use up the limit and SHALL NOT be an error. The command SHALL print
the number of waiting reports. Its dry run SHALL count a report as in the archive only when the last kept answer for
its address is a PDF. With the switch and no limit the dry run's number of requests SHALL equal the number of reports
the run leaves waiting. With a limit the dry run counts each archived copy and each stored text against the limit
before it is read, while the run does not count one that turns out unreadable and goes on past it, so the run MAY leave
more reports waiting than the dry run's requests and SHALL NOT leave fewer. The switch SHALL be refused together with
`--refetch-unreadable`.

#### Scenario: Report never obtained
- **WHEN** one report has no copy in the archive and the command runs with `--archive-only`
- **THEN** no request is made, no reading is stored, and the command reports 1 waiting report

#### Scenario: A limit and an archived report that cannot be read
- **WHEN** the first report's archived PDF cannot be read, the second has no copy, and the command runs with `--archive-only --limit 1`
- **THEN** the dry run counts 0 requests, and the run does not count the first report against the limit and leaves the second waiting

#### Scenario: New report reader
- **WHEN** the report reader's version changed and the report's text is stored
- **THEN** the report is read again from its stored text and no request is made

### Requirement: Committee reports read article numbers with dots
In a committee report, and in no other document, the system SHALL take as an article heading a heading whose number has dots, with a book number in Roman figures or not ("Art. 2.11", "Art. XIV.1"), with or without the title of the article behind it ("Art. 9.1.2. Definities"), or two such numbers each with a title in brackets joined by "en", "et" or a range word. A title that wraps over lines, or prints a colon or a comma, SHALL be taken only when the heading is the whole block of at most three lines, every further line starting in lower case and no line or title ending as a cut sentence does. Such numbers SHALL be ordered and linked apart from whole numbers.

#### Scenario: A bill that writes a code
- **WHEN** a report's discussion prints "Art. 1.11 en 1.12" and "Art. 2.11"
- **THEN** a passage is stored under each heading, with the numbers "1.11", "1.12" and "2.11"

#### Scenario: The main documents
- **WHEN** a paragraph of a bill opens with "Art. 2.11"
- **THEN** the reader of main documents takes no article heading from it

#### Scenario: A title that runs over two lines
- **WHEN** a block of a report is "Art. 9.1.19. Opzegging van de borgtocht" with "voor onbepaalde duur" on its second line
- **THEN** it is an article heading of article 9.1.19, and the reader of main documents takes none from it

#### Scenario: Two titled articles in one heading
- **WHEN** a report prints "Art. 9.1.20. (Omvang van de dekking) en art. 9.1.21. (Pluraliteit van borgen)"
- **THEN** one passage is stored under it, with the numbers "9.1.20" and "9.1.21"

### Requirement: A vote is not filed under a dotted article it does not speak of
A vote sentence printed in a passage whose heading has dotted numbers SHALL be stored under no article when it names article numbers and none of them is one the heading prints (for a heading that prints a range, none lies between its lowest and highest number). Articles of the Chamber's Rules SHALL NOT count as named. A sentence that names no article SHALL stay with the passage it is printed in, and so SHALL every sentence under a heading with whole numbers only.

#### Scenario: The bill's article after the inserted ones
- **WHEN** "Het geheel van het aldus geamendeerde artikel 2 wordt aangenomen met 10 stemmen en 2 onthoudingen." is printed after the vote on "Art. 7.7.16"
- **THEN** it is stored under no article

#### Scenario: A heading that was not read
- **WHEN** a vote on "artikel 9.1.19" follows the heading "Art. 9.1.11" because a heading in between was not read
- **THEN** the sentence is stored under no article

#### Scenario: Inside a range
- **WHEN** "Artikel 1.2 wordt aangenomen" stands under "Art. 1.1 tot 1.4"
- **THEN** it is stored under that passage

### Requirement: A passage under numbers with dots only is shown beside no change
The comparison of versions reads whole article numbers only. A passage whose heading prints numbers with dots only SHALL be listed and counted as listed only, whatever the numbering of its part: the Discussion page and the passage's page SHALL say that it is shown beside no change, and the JSON list and the file SHALL give its numbering as "uncertain", with no numbering document and the reason. A part that holds both such passages and passages under whole numbers SHALL say how many of its passages are shown beside changes. The Discussion page SHALL list the articles with dotted numbers after those with whole numbers, under a note that says why.

#### Scenario: A report on a bill that inserts a code
- **WHEN** a report of the first reading prints passages under "Art. 2" and under "Art. 7.1.1"
- **THEN** the first is shown beside changes of the bill's article 2, the second is listed only, and "Art. 7.1.1" is listed after the whole numbers

### Requirement: The Discussion page lists every stored vote sentence
The Discussion page of a dossier SHALL list the parts that hold vote sentences and are neither the discussion of the articles nor the votes, and their sentences among those listed under no article heading.

#### Scenario: A vote in the introduction
- **WHEN** a report's only vote outside its discussion stands in the introductory statement
- **THEN** the page lists the sentence under the votes listed under no article heading, with the part it stands in

#### Scenario: A part that prints votes and no article heading
- **WHEN** a report's votes on the considerations of a resolution are listed and the report prints no article heading
- **THEN** the page does not list that part or that report under "Not read" for want of an article heading

### Requirement: A passage shows what could not be read
A passage whose blocks include a not-text block of its language, or of none, outside the page margins SHALL show it in its place as not read, with the reason, on the passage page, in the change inspector and in the API (empty `text`, the reason under `not_read`), never as words of the document. A vote sentence SHALL NOT be carried on from one block to another across a not-text block of its language, or of none, outside the page margins.

#### Scenario: A coded paragraph in a commentary
- **WHEN** a paragraph under an article heading could not be read
- **THEN** the passage page says so in its place and shows none of the reason as printed words

#### Scenario: A sentence cut by a gap
- **WHEN** a sentence is left open at the end of a block and a not-text block follows
- **THEN** the sentence is not joined with the block after the gap
