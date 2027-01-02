# compare-island Specification

## Purpose
TBD - created by archiving change add-compare-island. Update Purpose after archive.

## Requirements

### Requirement: Optional view controls
When scripts run, the comparison page SHALL offer controls to show only changed paragraphs, to show both versions or only the earlier or only the later text, and to move to the previous or next changed paragraph with the position stated in words. When no paragraph is marked as changed, the controls SHALL NOT appear.

#### Scenario: Later text only
- **WHEN** the reader chooses the later text
- **THEN** removed text is hidden and added text is shown without marking

#### Scenario: Stepping
- **WHEN** the reader presses "Next change" on the last change
- **THEN** the first change receives focus and the position reads "Change 1 of N"

### Requirement: The page does not depend on the controls
The comparison SHALL be complete and usable without scripts, and the controls SHALL change only how the server-rendered result is displayed.

#### Scenario: Scripts disabled
- **WHEN** the page is loaded without JavaScript
- **THEN** the form, the summary and the marked comparison are present and the controls are absent

#### Scenario: Result replaced
- **WHEN** the reader picks other versions and the result is replaced
- **THEN** the controls count the changes of the new result

### Requirement: Built file matches its source
The served script SHALL be the build of the source in the repository, and the automated checks SHALL fail when it is not.

#### Scenario: Stale build
- **WHEN** the source changes and the built file is not rebuilt
- **THEN** the check that compares a fresh build with the committed file fails

### Requirement: A new comparison is announced in one line
When the reader chooses other versions and scripts replace the result, the page SHALL announce the two versions, the language and the counts, or the reason nothing is compared, and SHALL NOT announce the text of the bill.

#### Scenario: Another version chosen
- **WHEN** the result is replaced
- **THEN** the status line names the versions and the number of paragraphs changed, moved, added, removed and unchanged

### Requirement: Back shows a page whose controls match its text
Going back or forward in the browser's history of a comparison SHALL load the page of that address again. The view controls SHALL work afterwards, and the lists of versions SHALL name the versions shown.

#### Scenario: Back after a change was opened
- **WHEN** a reader chooses another version, hides removed words, opens a change and presses Back
- **THEN** the comparison of the chosen versions is shown with every change marked, the controls say so and work, and the list names the chosen version
