## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: The comparison page links to the votes and names no cause
When at least one vote read in bulk prints the dossier's number, the comparison page SHALL say on which dates such votes took place in plenary and link to the dossier's Votes page. It SHALL say that a vote is a fact of its day and is not shown as the cause of any change between the versions, and SHALL NOT attach a vote to a changed paragraph.

#### Scenario: Vote stored
- **WHEN** a vote of 4 December 2025 prints the dossier's number
- **THEN** the page gives that date with a link to the Votes page and the statement that it is not shown as a cause

#### Scenario: No vote stored
- **WHEN** no vote read in bulk prints the dossier's number
- **THEN** the page shows no such line
