## MODIFIED Requirements

### Requirement: A passage is tied to an article by its printed heading alone
The system SHALL cut the commentary, the opinion, and the article-by-article discussion and the votes part of a committee report into passages at article headings that stand on a line of their own ("Art. 5", "Artikel 5", "Artikelen 5 tot 9", "Article 1er", "Art. 5 à 9", "Art. 4/1 (nieuw)", "Art. 8/1 et 8/2 (nouveaux)", "Art. 4 (nouveau) à art. 6 (nouveau)", "Art. 121/1er (nouveau)", "Enig artikel"). A passage SHALL run from its heading to the line before the next article heading of its language, a division heading, a line of asterisks or a title line of its language or of a block without a determined language. A title line is a line that prints only "Opschrift", "OPSCHRIFT", "Intitulé" or "INTITULÉ", with or without "(nieuw)" or "(nouveau)" and a full stop, not left open by the line before it and not run on in lower case by the line after it: it heads what is said of the title of the text, which stands under no article. A list or a range in a heading MAY repeat "art.", "artikel" or "article" behind its joiner, in either initial case; the first word of a heading is capitalised. In a committee report, a heading whose line breaks off inside a note on the earlier number ("(vroeger ...", "(ancien ...") SHALL be read together with the next line when the two read as one heading. "er" behind the number that follows a slash is part of the number as printed and SHALL NOT be part of its key. The article numbers of a passage SHALL be those its heading prints, in one spelling; a range of whole numbers SHALL be the numbers it spans, and a range between numbers that are not whole SHALL be its two ends, marked as such. A number inside a sentence SHALL NOT be a heading, and no passage SHALL be tied to an article by its wording.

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
