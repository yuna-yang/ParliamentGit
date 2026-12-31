## MODIFIED Requirements

### Requirement: The comparison page says what the other program methods found
For versions located by software, the comparison page SHALL show one line, beside and not instead of the notice that no editor checked the versions, saying for each such version whether the program methods agree on where it starts and ends, agree within the stated tolerance, or disagree, with a link to the methods' answers. The number of methods said to agree SHALL count only the methods that give paragraphs; a bookmark of the PDF, which gives pages, SHALL be named apart. The line SHALL say that agreement of methods is evidence and not proof. A stored check made for other first and last paragraphs than the version has now SHALL NOT be shown as its check. The line SHALL stand outside the part replaced on a new selection and SHALL NOT appear on the comparison of a release.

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
