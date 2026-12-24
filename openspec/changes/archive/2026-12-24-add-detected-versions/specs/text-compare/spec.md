## MODIFIED Requirements

### Requirement: Editor-declared text stages
For a dossier imported from a case file, a version of the bill's text SHALL exist only as declared in the manifest: a run of blocks of an imported document, or a pointer to an earlier stage. Import SHALL stop when a declared run does not exist, a key repeats, a pointer names a stage not declared before it, or the evidence block of a pointer does not contain a resolved reference to the document of the stage it points to, either as a whole or to a page of that stage. For a dossier read in bulk, versions are those found by software (see detected-versions).

#### Scenario: Pointer without evidence
- **WHEN** a stage is declared the same as another but its evidence block does not refer to that stage's document
- **THEN** import stops and no stage is stored

#### Scenario: Pointer by whole-document reference
- **WHEN** the evidence block says the text is identical to the text adopted by the committee "(DOC 55 3469/004)" and the target stage is in document 004
- **THEN** the pointer is accepted

### Requirement: Limits are stated
The comparison page SHALL state who located the versions (an editor's choice recorded in the case file, or software) and which kinds of difference are not shown. For versions found by software it SHALL also state that footnotes printed at the foot of a page are compared with the text, that annexes are left out, and that amendments and votes have not been read for the dossier.

#### Scenario: Reader opens the page
- **WHEN** the page of a dossier with editor-declared versions is shown
- **THEN** the note about the editor's choice and about hyphens and quotation marks is visible

#### Scenario: Detected versions
- **WHEN** the page of a dossier with detected versions is shown
- **THEN** the note says software decided the versions, and the page does not promise amendments or votes

## ADDED Requirements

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
