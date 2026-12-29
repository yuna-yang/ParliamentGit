## MODIFIED Requirements

### Requirement: A passage stands beside a change only in the numbering it speaks of
The system SHALL store for each part whose article numbers its passages follow: the commentary those of the bill printed in its document, when the document prints one commentary and one bill and the commentary is not about the articles of an agreement that the bill approves; the opinion those of the preliminary draft, always; a plain committee report those of the dossier's single main document when it names the first reading or no reading and no adopted text precedes it, and those of the articles adopted at first reading when it names the second reading and the dossier page lists exactly one such document as the last adopted text before it. An opinion SHALL be shown beside no paragraph of the bill: equal numbers of articles do not establish that each article kept its number. Its reason SHALL say whether the document prints one draft, one opinion and one bill and whether the draft and the bill print the same number of articles in both languages, divided alike over their chapters; chapters printed in only one of the two SHALL count as divided differently, in Dutch and in French alike. For the opinion and in every other case the numbering SHALL be stored as not established with the reason, and the passages SHALL be listed on the dossier's Discussion page, counted, and shown beside no change. The numbers of the draft SHALL never be translated into those of the bill.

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
