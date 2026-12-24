# text-compare Specification

## Purpose
TBD - created by archiving change add-compare. Update Purpose after archive.

## Requirements

### Requirement: Editor-declared text stages
A version of the bill's text SHALL exist only as declared in the manifest: a run of blocks of an imported document, or a pointer to an earlier stage. Import SHALL stop when a declared run does not exist, a key repeats, a pointer names a stage not declared before it, or the evidence block of a pointer does not contain a resolved reference to the document of the stage it points to, either as a whole or to a page of that stage.

#### Scenario: Pointer without evidence
- **WHEN** a stage is declared the same as another but its evidence block does not refer to that stage's document
- **THEN** import stops and no stage is stored

#### Scenario: Pointer by whole-document reference
- **WHEN** the evidence block says the text is identical to the text adopted by the committee "(DOC 55 3469/004)" and the target stage is in document 004
- **THEN** the pointer is accepted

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

### Requirement: Comparison page
The system SHALL offer a page to choose two versions and a language and SHALL show a summary and the paragraphs with additions and removals marked in a way that does not depend on colour, each paragraph linked to its block in the source document. The page SHALL work without JavaScript; with HTMX the result alone is replaced. An unknown version or a language the versions do not share SHALL give a "not found" answer with an explanation.

#### Scenario: Same text by the document's statement
- **WHEN** one of the chosen versions points to the other
- **THEN** the page says the document states the text is identical, links to that sentence, and marks nothing as changed

#### Scenario: HTMX request
- **WHEN** the comparison is requested by HTMX
- **THEN** only the result fragment is returned

### Requirement: Limits are stated
The comparison page SHALL state that versions are an editor's choice and which kinds of difference are not shown.

#### Scenario: Reader opens the page
- **WHEN** the page is shown
- **THEN** the note about the editor's choice and about hyphens and quotation marks is visible

### Requirement: Explanations reach the reader in every mode
When a comparison cannot be shown (unknown version, no shared language, a version that can no longer be located), the explanation SHALL be displayed both on a full page load and when the result is replaced by HTMX, and the language choices SHALL match the chosen versions. When both versions are pointers to the same text, each document's statement SHALL be cited.

#### Scenario: Language not shared, by HTMX
- **WHEN** HTMX requests a language the two versions do not share
- **THEN** the fragment is delivered so that it is displayed, with the explanation and the current language list

#### Scenario: Two pointers
- **WHEN** documents 003 and 005 each say their text is identical to document 001 and the two are compared
- **THEN** both statements are cited with their passages
