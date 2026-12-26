# text-compare Specification

## Purpose
TBD - created by archiving change add-compare. Update Purpose after archive.

## Requirements

### Requirement: Editor-declared text stages
For a dossier imported from a case file, a version of the bill's text SHALL exist only as declared in the manifest: a run of blocks of an imported document, or a pointer to an earlier stage. Import SHALL stop when a declared run does not exist, a key repeats, a pointer names a stage not declared before it, or the evidence block of a pointer does not contain a resolved reference to the document of the stage it points to, either as a whole or to a page of that stage. For a dossier read in bulk, versions are those found by software (see detected-versions).

#### Scenario: Pointer without evidence
- **WHEN** a stage is declared the same as another but its evidence block does not refer to that stage's document
- **THEN** import stops and no stage is stored

#### Scenario: Pointer by whole-document reference
- **WHEN** the evidence block says the text is identical to the text adopted by the committee "(DOC 55 3469/004)" and the target stage is in document 004
- **THEN** the pointer is accepted

### Requirement: Deterministic word-level comparison
The system SHALL compare two versions in one language by aligning paragraphs and then comparing words, giving the same result for the same input. Changed numbers, punctuation, negations, letter case and accents SHALL be reported. A hyphen SHALL be ignored only between two letters or after a letter at the end of a word; a hyphen between digits or standing alone SHALL be compared. Differences consisting only of the style of quotation marks or apostrophes, of spacing, of the Unicode encoding of the same character, or of invisible soft hyphens SHALL NOT be reported. Before alignment, in both versions alike, an article number printed on a line of its own SHALL be joined to the following paragraph, also when it carries the note of its former number ("vroeger art.", "ancien art.") or that it is new ("nieuw", "nouveau"), and a paragraph ending without closing punctuation SHALL be joined to a following paragraph that starts with a lower-case letter. Blocks whose language could not be determined SHALL be part of the text in every language.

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

### Requirement: Comparison page
The system SHALL offer a page to choose two versions and a language and SHALL show a summary and the paragraphs with additions and removals marked in a way that does not depend on colour, each paragraph linked to its block in the source document. The page SHALL work without JavaScript; with HTMX the result alone is replaced. An unknown version or a language the versions do not share SHALL give a "not found" answer with an explanation.

#### Scenario: Same text by the document's statement
- **WHEN** one of the chosen versions points to the other
- **THEN** the page says the document states the text is identical, links to that sentence, and marks nothing as changed

#### Scenario: HTMX request
- **WHEN** the comparison is requested by HTMX
- **THEN** only the result fragment is returned

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. For versions found by software it SHALL also state that footnotes printed at the foot of a page are compared with the text, that annexes are meant to be left out but a version can run on into one, and, for whichever of amendments and votes nothing is stored for the dossier, that they have not been read.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice and about hyphens and quotation marks is visible

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown and neither an amendment nor a vote is stored for it
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

#### Scenario: Detected versions with a vote stored
- **WHEN** a vote read in bulk prints the dossier's number
- **THEN** the page does not say that votes have not been read

### Requirement: Explanations reach the reader in every mode
When a comparison cannot be shown (unknown version, no shared language, a version that can no longer be located), the explanation SHALL be displayed both on a full page load and when the result is replaced by HTMX, and the language choices SHALL match the chosen versions. When both versions are pointers to the same text, each document's statement SHALL be cited.

#### Scenario: Language not shared, by HTMX
- **WHEN** HTMX requests a language the two versions do not share
- **THEN** the fragment is delivered so that it is displayed, with the explanation and the current language list

#### Scenario: Two pointers
- **WHEN** documents 003 and 005 each say their text is identical to document 001 and the two are compared
- **THEN** both statements are cited with their passages

### Requirement: The page says who located the versions
When the versions being compared were found by software, the comparison page SHALL say so, say that no editor checked them and that they may start or end a few lines off, and SHALL NOT say they are an editor's choice.

#### Scenario: Bulk dossier
- **WHEN** a reader opens the comparison of a dossier whose versions were detected
- **THEN** the page carries that notice and names the finder version

### Requirement: A dossier with fewer than two versions is explained
When fewer than two versions exist, the comparison page SHALL say that nothing is compared. When software found exactly one, the page SHALL name it and link to its document, and SHALL NOT speak of versions in the plural or of an editor's choice.

#### Scenario: One detected version
- **WHEN** only the bill as introduced was found
- **THEN** the page names that version, links to its document and says the other documents gave none

### Requirement: The comparison is fully addressable
The address of the comparison page SHALL carry the two versions, the language and, when one is selected, the change (`row`, `change`). Opened as a page, such an address SHALL show the same comparison with that change's detail beside it and the change marked as selected. When a change is selected with HTMX, that address SHALL be put in the address bar.

#### Scenario: Copied link
- **WHEN** a reader opens the comparison address with a row and a change
- **THEN** the page shows the comparison, the detail of that change, and marks the change as the current one

### Requirement: Parameters are never ignored
A parameter name the comparison does not know, or a name given twice, SHALL be refused with "bad request" and an explanation. An unknown version or language, and a change that is not part of the comparison, SHALL answer "not found". A row or change SHALL be read only when written in ASCII digits without a sign, a space, a separator or a leading zero; any other spelling names no change and SHALL answer "not found", never the change of the number it resembles. An address that names the version of the comparison software, with or without a selected change, SHALL answer "not found" and say why when that version is not the running one. For a dossier with fewer than two versions, only the address without parameters SHALL be the page that says nothing is compared; with any parameter the answer SHALL be "not found".

#### Scenario: Mistyped parameter
- **WHEN** the address says `form=bill` instead of `from=bill`
- **THEN** the answer is "bad request" naming the parameter, and no comparison is shown

#### Scenario: Other engine version
- **WHEN** an address selects a change and names a comparison software version that is not the running one
- **THEN** the answer is "not found" and says the change numbering may differ

#### Scenario: Other engine version without a change
- **WHEN** an address names two versions and a comparison software version that is not the running one, and no row
- **THEN** the answer is "not found", says which software runs, and shows the comparison with no change selected

#### Scenario: Number spelled another way
- **WHEN** the address gives `row=0_2`, `row=+2`, `row=02` or a digit of another script
- **THEN** the answer is "not found" and row 2 is not shown as selected

#### Scenario: Parameters on a dossier with one version
- **WHEN** an address names versions, a language, a row or an engine for a dossier that has fewer than two versions
- **THEN** the answer is "not found" with an explanation, and the address without parameters still answers with the page that says nothing is compared

### Requirement: A changed paragraph names the amendments that propose its wording
In the comparison of a working copy, under each changed or added paragraph for which an amendment read for the dossier matches by the rule of the change detail, the page SHALL show one collapsed line per amendment, "Amendment no. N in document M proposed wording that matches this change", which opens to: that the match was made by software on wording, with the matcher's version; that it does not show the amendment was adopted or is why the text changed; whether software read the amendment; and links to the amendment as printed and to the block of its proposed text. The page SHALL say how many paragraphs have such a line and that a stock phrase can match several amendments. The lines SHALL NOT be shown in the comparison of a release. A dossier without read amendments SHALL show none, and the page SHALL say whether amendments were read for the dossier.

#### Scenario: Wording proposed by amendment 1
- **WHEN** the later version's second article is the wording amendment 1 of document 002 proposes
- **THEN** the line "Amendment no. 1 in document 002 proposed wording that matches this change" stands collapsed under that paragraph

#### Scenario: Amendment not read
- **WHEN** the only amendment with that wording is stored as not read
- **THEN** no line is shown

#### Scenario: Large dossier
- **WHEN** a dossier has 92 read amendments and 436 changed or added paragraphs
- **THEN** the lines are computed with the request, from wording prepared once for the page

### Requirement: The comparison page says what the other program methods found
For versions located by software, the comparison page SHALL show one line, beside and not instead of the notice that no editor checked the versions, saying for each such version whether the program methods agree on where it starts and ends, agree within the stated tolerance, or disagree, with a link to the methods' answers. The number of methods said to agree SHALL count only the methods that give paragraphs; a bookmark of the PDF, which gives pages, SHALL be named apart. The line SHALL say that agreement of methods is evidence and not proof. A stored check made for other first and last paragraphs than the version has now SHALL NOT be shown as its check. The line SHALL stand outside the part replaced on a new selection and SHALL NOT appear on the comparison of a release.

#### Scenario: Methods agree within the tolerance
- **WHEN** three methods give the same last paragraph and first paragraphs within 6 blocks of each other, and the PDF's bookmark gives the pages the text lies on
- **THEN** the line reads "document 001: 3 program methods agree on the last paragraph and within 6 blocks on the first; the text lies on the pages the PDF's bookmark gives" and links to the checks of the dossier

#### Scenario: Only a bookmark answered beside the first way
- **WHEN** no second method gives paragraphs and the text lies on the pages the PDF's bookmark gives
- **THEN** the line says so and does not say that methods agree

#### Scenario: Methods disagree
- **WHEN** the methods disagree on a version
- **THEN** the line says so, tells the reader to see the check, and is shown as a warning

#### Scenario: One method differs alone
- **WHEN** the methods disagree and without one of them the others agree within the tolerance
- **THEN** the line still says that the methods disagree and is shown as a warning, and names the one method that differs beyond the tolerance

#### Scenario: The version was stored again
- **WHEN** a version has other first and last paragraphs than the stored check was made for
- **THEN** the line says the version was not cross-checked since it was last stored

### Requirement: The comparison page links to the votes and names no cause
When at least one vote read in bulk prints the dossier's number, the comparison page SHALL say on which dates such votes took place in plenary and link to the dossier's Votes page. It SHALL say that a vote is a fact of its day and is not shown as the cause of any change between the versions, and SHALL NOT attach a vote to a changed paragraph.

#### Scenario: Vote stored
- **WHEN** a vote of 4 December 2025 prints the dossier's number
- **THEN** the page gives that date with a link to the Votes page and the statement that it is not shown as a cause

#### Scenario: No vote stored
- **WHEN** no vote read in bulk prints the dossier's number
- **THEN** the page shows no such line
