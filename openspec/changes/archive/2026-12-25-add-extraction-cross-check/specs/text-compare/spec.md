## ADDED Requirements

### Requirement: The comparison page says what the other program methods found
For versions located by software, the comparison page SHALL show one line, beside and not instead of the notice that no editor checked the versions, saying for each such version whether the program methods agree on where it starts and ends, agree within the stated tolerance, or disagree, with a link to the methods' answers. The line SHALL say that agreement of methods is evidence and not proof. A stored check made for other first and last paragraphs than the version has now SHALL NOT be shown as its check. The line SHALL stand outside the part replaced on a new selection and SHALL NOT appear on the comparison of a release.

#### Scenario: Methods agree within the tolerance
- **WHEN** four methods place a version within 6 blocks of each other
- **THEN** the line reads "document 001: 4 program methods agree within 6 blocks" and links to the checks of the dossier

#### Scenario: Methods disagree
- **WHEN** the methods disagree on a version
- **THEN** the line says so, tells the reader to see the check, and is shown as a warning

#### Scenario: The version was stored again
- **WHEN** a version has other first and last paragraphs than the stored check was made for
- **THEN** the line says the version was not cross-checked since it was last stored
