## MODIFIED Requirements

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Changed numbers, punctuation, negations, letter case and accents SHALL be reported. A hyphen SHALL be ignored only between two letters or after a letter at the end of a word; a hyphen between digits or standing alone SHALL be compared. Differences consisting only of the style of quotation marks or apostrophes, of spacing, of the Unicode encoding of the same character, or of invisible soft hyphens SHALL NOT be reported. Before alignment, in both versions alike, an article number printed on a line of its own SHALL be joined to the following paragraph, and a paragraph ending without closing punctuation SHALL be joined to a following paragraph that starts with a lower-case letter. Blocks whose language could not be determined SHALL be part of the text in every language.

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

## ADDED Requirements

### Requirement: Explanations reach the reader in every mode
When a comparison cannot be shown (unknown version, no shared language, a version that can no longer be located), the explanation SHALL be displayed both on a full page load and when the result is replaced by HTMX, and the language choices SHALL match the chosen versions. When both versions are pointers to the same text, each document's statement SHALL be cited.

#### Scenario: Language not shared, by HTMX
- **WHEN** HTMX requests a language the two versions do not share
- **THEN** the fragment is delivered so that it is displayed, with the explanation and the current language list

#### Scenario: Two pointers
- **WHEN** documents 003 and 005 each say their text is identical to document 001 and the two are compared
- **THEN** both statements are cited with their passages
