## ADDED Requirements

### Requirement: Notes at the foot of a page are no part of a version
A block of the role `footnote` SHALL be no paragraph of a version, in the comparison, the counts, the trace of a paragraph through the versions and a release, also where a version is marked as ending with one. The number that calls a note SHALL be shown raised, as printed, and SHALL NOT be compared. A number SHALL be taken for a call only when a note on the same page has it, and when in the text of one language on that page it is set against exactly one word, date, closing mark, number of an act the document also prints without it ("2016/679") or stop behind such a one; a block without a language counts in every language of its page. Behind a word and a full stop it is none when the sentence goes on ("artikel.2, § 1"). A place where it cannot be told whether the note is called, as a figure too many in the number of an act, SHALL count as one, and no number SHALL be taken out there or beside it. It SHALL NOT be one behind a unit or a formula ("km2", "CO2"), behind a word that is numbered itself ("artikel5", "artikel 20112"), behind a word the document prints with that number where no such note stands, or behind an abbreviation the document never prints without a number, unless the number stands nowhere else in that language on the page. In doubt the number SHALL stay in the text and be compared.

#### Scenario: One note more before it
- **WHEN** the bill prints "Enabel8" and the adopted text "Enabel3", and each page has a note with that number
- **THEN** the paragraph is unchanged and the page shows the number raised

#### Scenario: A number of the text
- **WHEN** a page with a note 2 prints "NIS2" and a call 2 behind another word
- **THEN** only the other number is taken for the call

#### Scenario: A call hidden in a number
- **WHEN** a page with a note 2 prints "2022/25552" and "NIS2", and the act stands nowhere without the 2
- **THEN** both numbers stay in the text

#### Scenario: An article number with a raised part
- **WHEN** one version prints "artikel 20111" and the other "artikel 20112", and each page has a note with the last figure
- **THEN** the paragraph is shown as changed

#### Scenario: A version that ends on a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is found and its last paragraph is the one before the note

### Requirement: A paragraph cut by a page is one paragraph
In both versions alike, the last paragraph of a page that has no closing punctuation, or that ends in a quotation mark or bracket while the next page goes on in lower case, SHALL be joined to the first one of the page after it whatever that begins with, unless its last stored line is shorter than seven tenths of the longest line of its page, as where a paragraph ends; or the first is a number, a table's row or caption, or a heading or the title under its number; or the second opens with the mark of a list or of a numbered paragraph, a heading or a caption; or the second opens as a sentence does, with a capital on an article, a preposition or a conjunction, while the last word of the first leaves no sentence open. A number behind which a comma or a word as "van" stands ("5°, pour autant que", "6° van de wet") is a reference and no mark, unless the text over it ends in the "or" or "and" of a list. A mark in lower case ("c)") behind a paragraph without any closing mark is joined, on one page as over two, by the older rule for lower case.

#### Scenario: A year on the next page
- **WHEN** a page ends with "het schaap voor 1 juni" and the next one begins with "2025 werd gevaccineerd"
- **THEN** both are one paragraph

#### Scenario: Quoted words at the foot of a page
- **WHEN** a page ends with "worden de woorden “een lidstaat”" and the next one begins with "vervangen door"
- **THEN** both are one paragraph

#### Scenario: A title without a stop
- **WHEN** a page ends with the short line "Art. 7.3.44. Voortijdige beëindiging" and the next one begins with "Bruikleen eindigt"
- **THEN** they stay two paragraphs

#### Scenario: A list goes on
- **WHEN** a page ends with "... opvraagbare vorm; of" and the next one begins with "2° door een nauwkeurig verslag"
- **THEN** they stay two paragraphs

#### Scenario: The title of an article
- **WHEN** a page ends with "Art. 7.4.42. Ignorance du mandataire" and the next one begins with "Lorsque le mandataire"
- **THEN** they stay two paragraphs

## MODIFIED Requirements

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. It SHALL state that a word broken at the end of a printed line is compared as the other version prints it and that a line holding only the number of an article, chapter, title, section or book is taken as a heading of its own, where the stored text shows the line ends, and that both versions are shown as printed. It SHALL state that differences only in spaces or capitals are not shown, that some of these are corrections the Chamber printed, that a printed note of a former number names the paragraph compared, and what is marked as moved. It SHALL state that notes at the foot of a page are left out where the software recognised them and that the number that calls one is shown and not compared. It SHALL state what is still shown as a change although the wording is the same (several paragraphs, a list or a quoted text that one printing stores as one block and the other as several) with the share measured on a named set of comparisons at a named date. For versions found by software it SHALL also state that a note at the foot of a page that was not recognised is compared with the text, that annexes are meant to be left out but a version can run on into one, and, for whichever of amendments and votes nothing is stored for the dossier, that they have not been read.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice, about hyphens and quotation marks, about words broken at a line end and about what is still shown as a change is visible

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown and neither an amendment nor a vote is stored for it
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

#### Scenario: Detected versions with a vote stored
- **WHEN** a vote read in bulk prints the dossier's number
- **THEN** the page does not say that votes have not been read
