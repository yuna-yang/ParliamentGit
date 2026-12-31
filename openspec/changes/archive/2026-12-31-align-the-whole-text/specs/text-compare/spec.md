## MODIFIED Requirements

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Paragraphs SHALL be paired in one alignment of the whole text, in order: of all ways to pair them without crossing, the one with the most identical pairs, then the most pairs whose words are at least half alike, then the highest similarity in all. Changed numbers, punctuation, negations, letter case and accents SHALL be reported. A hyphen SHALL be ignored only between two letters or after a letter at the end of a word; a hyphen between digits or standing alone SHALL be compared. Differences consisting only of the style of quotation marks or apostrophes, of spacing, of the Unicode encoding of the same character, or of invisible soft hyphens SHALL NOT be reported. Before alignment, in both versions alike, an article number printed on a line of its own SHALL be joined to the following paragraph, also when it carries the note of its former number ("vroeger art.", "ancien art.") or that it is new ("nieuw", "nouveau"), and a paragraph ending without closing punctuation SHALL be joined to a following paragraph that starts with a lower-case letter. Blocks whose language could not be determined SHALL be part of the text in every language.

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
- **THEN** the three are unchanged and the two reworded, and only the moved two are shown as removed and added
