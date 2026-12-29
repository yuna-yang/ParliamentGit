## MODIFIED Requirements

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
