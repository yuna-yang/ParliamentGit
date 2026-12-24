# text-compare Specification

## Purpose
TBD - created by archiving change add-compare. Update Purpose after archive.

## Requirements

### Requirement: Editor-declared text stages
A version of the bill's text SHALL exist only as declared in the manifest: a run of blocks of an imported document, or a pointer to an earlier stage. Import SHALL stop when a declared run does not exist, a key repeats, a pointer names a stage not declared before it, or the evidence block of a pointer does not contain a resolved reference to the document and page of the stage it points to.

#### Scenario: Pointer without evidence
- **WHEN** a stage is declared the same as another but its evidence block does not refer to that stage's document and page
- **THEN** import stops and no stage is stored

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Changed numbers, punctuation, negations, letter case and accents SHALL be reported. Differences consisting only of hyphens, of the style of quotation marks or apostrophes, or of spacing SHALL NOT be reported.

#### Scenario: A number changes
- **WHEN** "dertig dagen" becomes "zestig dagen"
- **THEN** "dertig" is marked removed and "zestig" added, and the surrounding words are unmarked

#### Scenario: Word split at a line end
- **WHEN** one version reads "iden-tique" because of a line break and the other "identique"
- **THEN** no change is reported

#### Scenario: Inserted paragraph
- **WHEN** the later version has a paragraph the earlier one lacks
- **THEN** that paragraph is shown as added and the paragraphs around it stay paired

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
