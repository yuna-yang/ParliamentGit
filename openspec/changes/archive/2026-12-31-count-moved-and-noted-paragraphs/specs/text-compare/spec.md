## ADDED Requirements

### Requirement: A printed note names the partner of an article or a division
Where the later version prints the former number of an article or a division behind its heading ("Art. 4 (vroeger art. 3)", "HOOFDSTUK 3 (ancien chapitre 2)"), the system SHALL pair it with the paragraph of the earlier version that bears that number, before the alignment, whatever their similarity and order.

#### Scenario: An article rewritten and renumbered
- **WHEN** the later version prints "Art. 4 (vroeger art. 3)" with a text that shares few words with article 3 of the earlier version
- **THEN** the two are shown as one changed paragraph

### Requirement: Notes are read against the numbering they were printed for
When the earlier version prints such notes itself, the partner SHALL be the paragraph with the same note, or the one without a note that bears the number. The pair SHALL be made only when exactly one such paragraph exists and has no partner yet. A paragraph marked "(nieuw)" or "(nouveau)" SHALL be shown as added when the earlier version prints no notes. A note that names no paragraph, or several, SHALL be ignored.

#### Scenario: Notes in both versions
- **WHEN** both versions print "Art. 4 (vroeger art. 3)"
- **THEN** the two are compared with each other

#### Scenario: New at the second reading
- **WHEN** the earlier version prints notes and the later one prints "Art. 5 (nieuw)"
- **THEN** the note is ignored and the article is paired by its words

### Requirement: Moved paragraphs are marked as moved
Of the paragraphs left without a partner, the system SHALL pair the largest possible number that are at least 80% alike, in any order, and SHALL mark each as moved, where the later version has it, with its anchors in both versions and its changed words marked. A moved paragraph SHALL be shown neither as removed nor as added.

#### Scenario: A list printed elsewhere
- **WHEN** two paragraphs stand at the end of the earlier version and, unchanged, at the start of the later one
- **THEN** both are marked as moved once, and nothing is shown as removed or added

## MODIFIED Requirements

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Paragraphs SHALL be paired in one alignment of the whole text, in order: of all ways to pair them without crossing, the one with the most identical pairs, then the most pairs whose words are at least half alike, then the highest similarity in all. Similarity SHALL be twice the longest sequence of words both paragraphs hold in order, by the words of both. The number of a division ("HOOFDSTUK 2") SHALL be joined to its title before the alignment, and a division SHALL be judged by its title, not by its number or note. Changed numbers, punctuation, negations and accents SHALL be reported. A hyphen SHALL be ignored only between two letters or after a letter at the end of a word; a hyphen between digits or standing alone SHALL be compared. Differences consisting only of the style of quotation marks or apostrophes, of spacing (also between the letters of a word), of letter case, of the Unicode encoding of the same character, or of invisible soft hyphens SHALL NOT be reported. Before alignment, in both versions alike, an article number printed on a line of its own SHALL be joined to the following paragraph, also when it carries the note of its former number ("vroeger art.", "ancien art.") or that it is new ("nieuw", "nouveau"), and a paragraph ending without closing punctuation SHALL be joined to a following paragraph that starts with a lower-case letter. Blocks whose language could not be determined SHALL be part of the text in every language.

#### Scenario: A number changes
- **WHEN** "dertig dagen" becomes "zestig dagen"
- **THEN** "dertig" is marked removed and "zestig" added, and the surrounding words are unmarked

#### Scenario: Word split at a line end
- **WHEN** one version reads "iden-tique" because of a line break and the other "identique"
- **THEN** no change is reported

#### Scenario: Range of numbers
- **WHEN** "artikelen 10-12" becomes "artikelen 1012"
- **THEN** a change is reported

#### Scenario: Inserted paragraph
- **WHEN** the later version has a paragraph the earlier one lacks
- **THEN** that paragraph is shown as added and the paragraphs around it stay paired

#### Scenario: Paragraph cut by a page break
- **WHEN** one printing cuts a paragraph at a page break and the other prints it whole
- **THEN** no paragraph is reported as added or removed for that reason

#### Scenario: Centred article number
- **WHEN** an article number is set across both columns and its language cannot be determined
- **THEN** it is part of the Dutch and of the French text, and a change of that number is reported

#### Scenario: Heading of a renumbered article
- **WHEN** the adopted text prints "Art. 4 (vroeger art. 3)" on a line of its own above the article
- **THEN** the heading is part of that article's paragraph and is not reported as an added paragraph

#### Scenario: A list that stands elsewhere
- **WHEN** two identical paragraphs move from the end of the text to its beginning, and three identical and two reworded paragraphs keep their order
- **THEN** the three are unchanged and the two reworded, and the other two are marked as moved

#### Scenario: Only spaces or capitals differ
- **WHEN** "etla durée" becomes "et la Durée"
- **THEN** no change is reported

#### Scenario: A chapter that got another number
- **WHEN** "HOOFDSTUK 2" with the title "Slotbepaling" is printed as "HOOFDSTUK 3" with the same title
- **THEN** the two are one paragraph, reworded in its number, and the new chapter 2 is added

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. It SHALL state that a word broken at the end of a printed line is compared as the other version prints it and that a line holding only the number of an article, chapter, title, section or book is taken as a heading of its own, where the stored text shows the line ends, and that both versions are shown as printed. It SHALL state that differences only in spaces or capitals are not shown, that some of these are corrections the Chamber printed, that a printed note of a former number names the paragraph compared, and what is marked as moved. It SHALL state what is still shown as a change although the wording is the same (several paragraphs, a list or a quoted text that one printing stores as one block and the other as several, and a paragraph cut by a page break before a capital letter or a number) with the share measured on a named set of comparisons at a named date. For versions found by software it SHALL also state that footnotes printed at the foot of a page are compared with the text, that annexes are meant to be left out but a version can run on into one, and, for whichever of amendments and votes nothing is stored for the dossier, that they have not been read.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice, about hyphens and quotation marks, about words broken at a line end and about what is still shown as a change is visible

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown and neither an amendment nor a vote is stored for it
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

#### Scenario: Detected versions with a vote stored
- **WHEN** a vote read in bulk prints the dossier's number
- **THEN** the page does not say that votes have not been read

### Requirement: A changed paragraph names what is printed under its article number
Under every reworded, moved or removed paragraph whose article, in the earlier version, has at least one passage stored in the numbering of that version, the comparison SHALL show a collapsed line that starts "Printed under this article number:" and names each passage by its source (the commentary, the committee report), its document number and its page, each opening the passage and the page of the official PDF. A passage of the opinion of the Council of State SHALL stand beside no paragraph (article-discussion). No line SHALL be shown while the discussion is switched off. The page SHALL say that the passages were found by software from the printed headings and checked by no editor, that a passage may be about another paragraph of the article, and that the site does not say that it led to the change. A paragraph the later version adds, and a paragraph under no article, SHALL get no line. A release-pinned comparison SHALL show no line.

#### Scenario: Three sources
- **WHEN** the commentary, the opinion and a report print a passage under "Art. 2" and the paragraph of article 2 is reworded
- **THEN** one line names the commentary and the report, and not the opinion, whose numbers are those of the preliminary draft

#### Scenario: No affirmative cause
- **WHEN** the comparison is shown with such lines
- **THEN** no text on it says that a passage is the reason or the cause of a change
