## MODIFIED Requirements

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. It SHALL state that a word broken at the end of a printed line is compared as the other version prints it and that a line holding only the number of an article, chapter, title, section or book is taken as a heading of its own, where the stored text shows the line ends, and that both versions are shown as printed. It SHALL state that differences only in spaces or capitals are not shown, that some of these are corrections the Chamber printed, that a printed note of a former number names the paragraph compared, and what is marked as moved. It SHALL state what is still shown as a change although the wording is the same (several paragraphs, a list or a quoted text that one printing stores as one block and the other as several, and a paragraph cut by a page break before a capital letter or a number) with the share measured on a named set of comparisons at a named date. For versions found by software it SHALL also state that footnotes printed at the foot of a page are compared with the text, that annexes are meant to be left out but a version can run on into one, and, for whichever of amendments and votes nothing is stored for the dossier, that they have not been read.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice, about hyphens and quotation marks, about words broken at a line end and about what is still shown as a change is on the page, under "About this comparison", where it may be folded

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown and neither an amendment nor a vote is stored for it
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

#### Scenario: Detected versions with a vote stored
- **WHEN** a vote read in bulk prints the dossier's number
- **THEN** the page does not say that votes have not been read

### Requirement: The comparison page says what the other program methods found
For versions located by software, the comparison page SHALL show one line, in addition to and not instead of the notice that no editor checked the versions, saying for each such version whether the program methods agree on where it starts and ends, agree within the stated tolerance, or disagree, with a link to the methods' answers. The number of methods said to agree SHALL count only the methods that give paragraphs; a bookmark of the PDF, which gives pages, SHALL be named apart. The line SHALL say that agreement of methods is evidence and not proof. A stored check made for other first and last paragraphs than the version has now SHALL NOT be shown as its check. The line SHALL stand outside the part replaced on a new selection and SHALL NOT appear on the comparison of a release.

#### Scenario: Methods agree within the tolerance
- **WHEN** only the PDF's bookmark answered beside the first way and the text lies on its pages
- **THEN** the line says that no second method gives paragraphs, and never that methods agree

#### Scenario: Three methods give the same paragraphs
- **WHEN** three methods give the same first and last paragraph and the PDF's bookmark gives the pages the text lies on
- **THEN** the line reads "document 001: 3 of 3 program methods agree on the first and the last paragraph; the text lies on the pages the PDF's bookmark gives" and links to the checks of the dossier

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
