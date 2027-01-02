## ADDED Requirements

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
