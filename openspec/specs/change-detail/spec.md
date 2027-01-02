# change-detail Specification

## Purpose
TBD - created by archiving change add-change-inspector. Update Purpose after archive.

## Requirements

### Requirement: Every change can be selected
Each change shown in a comparison SHALL be a link to a detail of that change. A removal directly followed by an addition SHALL count as one change. The link SHALL work without scripts; with scripts the detail SHALL appear beside the comparison without leaving the page.

#### Scenario: A replaced word
- **WHEN** the comparison shows "dertig" removed and "zestig" added at the same place
- **THEN** both are inside one link, and its detail gives "dertig" as the earlier and "zestig" as the later wording

#### Scenario: Scripts disabled
- **WHEN** the reader follows the link of a change without JavaScript
- **THEN** a page shows the same detail with a link back to the comparison

### Requirement: The detail cites the record
The detail SHALL show the wording before and after, a link to the block of each document where it is printed, and the same paragraph in every version of the text. For the two versions compared, what it says SHALL agree with the comparison.

#### Scenario: Added paragraph
- **WHEN** the selected change is a paragraph present only in the later version
- **THEN** the detail says the earlier version has no such paragraph and links to the later document's block

### Requirement: Amendments are matched by text and never presented as cause
The detail SHALL list the amendments read for the dossier, whether for a case file or by software, whose proposed text, in the language shown, contains the added words (additions of at least 24 letters and digits) or is at least 90% the same as the later paragraph, each with its sponsors as printed, a link to the proposed text, and the plenary decisions stored for it. An amendment stored as not read SHALL match nothing. The detail SHALL say of an amendment read by software that it was, and SHALL state that a match shows where wording was proposed and not that it was adopted. Differences of line-end hyphens, spacing and quotation marks SHALL NOT prevent a match.

#### Scenario: Wording taken from an amendment
- **WHEN** an added paragraph stands word for word in the proposed text of amendment 1
- **THEN** amendment 1 is listed with a link to that proposed text

#### Scenario: A short added word
- **WHEN** the only addition is one short word that also occurs in an amendment
- **THEN** no amendment is listed on that ground

#### Scenario: Nothing matches
- **WHEN** no amendment proposes the wording
- **THEN** the detail says so and points to the committee report documents of the dossier, if any

#### Scenario: Amendment read by software
- **WHEN** the matching amendment was read by the bulk step
- **THEN** it is listed with the statement that software read it and no editor checked it

### Requirement: Addresses that name no change are explained
A request for a change that is not part of the comparison (unknown or negative position, an unchanged paragraph, unknown versions) SHALL get an explanation instead of another change's detail; as a page it SHALL answer 404.

#### Scenario: Stale address
- **WHEN** the row number is larger than the comparison
- **THEN** the answer explains that the change is not part of this comparison

### Requirement: The detail says when software located the versions
The detail of a change between versions found by software SHALL say, as a page of its own and beside the comparison alike, that the versions were found by software and not checked by an editor.

#### Scenario: Address of one change opened directly
- **WHEN** a reader opens the address of one change of a dossier with detected versions
- **THEN** the page carries that notice

### Requirement: The detail shows what is printed under the article number
The detail of a change SHALL show, under the heading "Printed under this article number", each passage the comparison names for its paragraph, with its source, document, page, the start of its printed text, a link to the whole passage and to its page of the official PDF, and the label that it was found by software and checked by no editor. When no passage is shown it SHALL say why (a paragraph the later version adds, a paragraph under no established article, or none read in that numbering) and link to the Discussion page. Nothing of this SHALL be shown while the discussion is switched off (article-discussion). A vote in committee SHALL be described as kept only as the sentence the report prints, joined to no amendment.

#### Scenario: Opinion on the same number
- **WHEN** the opinion prints a passage under "Article 2" and the draft and the bill print the same number of articles
- **THEN** the detail does not show it: the opinion's numbers are those of the preliminary draft and are listed on the Discussion page only

### Requirement: The detail leads back to its place in the text
The detail of a change shown with the comparison SHALL link, at its start and at its end, to the change in the text. The link SHALL work without scripts. The page of one change SHALL link to the change in the comparison.

#### Scenario: A change opened on a phone
- **WHEN** the reader selects a change, reads the detail under the bill and follows "Back to this change in the text"
- **THEN** the page shows the paragraph of that change again and the change has the focus

#### Scenario: Other versions chosen
- **WHEN** a change is selected and the reader then chooses another version
- **THEN** the detail of the former comparison is no longer shown

### Requirement: The hint about marked words
The comparison SHALL tell the reader to select a marked word only when words are marked.

#### Scenario: Nothing is marked
- **WHEN** no difference is found, or the two versions are the same text by statement
- **THEN** the comparison does not ask the reader to select a marked word

### Requirement: The empty place of the detail says what to do
When no change is selected and words are marked, the place of the detail SHALL say that choosing a marked word shows its explanation.

#### Scenario: Nothing is marked
- **WHEN** no word is marked
- **THEN** it says only that no change is selected

### Requirement: A missing match is not called a missing amendment
When no amendment matches the added words, the detail SHALL say that the software found none, SHALL name what it does not look for (additions shorter than the limit, amendments that only give an instruction) and SHALL link to the amendments of the dossier.

#### Scenario: A date replaced by an instruction
- **WHEN** an amendment says only that the words "1 april 2026" are replaced by "1 juni 2026", and the change shows that replacement
- **THEN** the detail does not say that no amendment proposes the words
