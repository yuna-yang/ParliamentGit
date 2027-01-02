## ADDED Requirements
### Requirement: Back shows a page whose controls match its text
Going back or forward in the browser's history of a comparison SHALL load the page of that address again. The view controls SHALL work afterwards, and the lists of versions SHALL name the versions shown.

#### Scenario: Back after a change was opened
- **WHEN** a reader chooses another version, hides removed words, opens a change and presses Back
- **THEN** the comparison of the chosen versions is shown with every change marked, the controls say so and work, and the list names the chosen version
