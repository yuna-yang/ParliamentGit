## ADDED Requirements

### Requirement: The compared text comes before its explanations
A comparison SHALL show the title of the bill, the choice of versions and the warnings, then the compared text, then the explanations under the heading "About this comparison". The statement that software found the versions and no editor has checked them, a passage that could not be read and the line on the program methods, unless they agree on every version, SHALL stand above the text and be visible without opening anything. Long explanations MAY be folded.

#### Scenario: Methods disagree
- **WHEN** the program methods disagree on where a version starts or ends
- **THEN** the line that says so stands above the text, unfolded

#### Scenario: No other method confirms a version
- **WHEN** no other program method answers for a version, or the check is older than the version
- **THEN** the line stands above the text as well

#### Scenario: Methods agree
- **WHEN** the methods agree on every version
- **THEN** the line stands under "About this comparison"

### Requirement: Every view of a dossier is headed by the title of the bill
The overview, timeline, amendments, votes, discussion, comparison and single-change pages of a dossier SHALL have the title of the bill as their main heading, marked as Dutch. The pages of a release SHALL use the title the release froze.

#### Scenario: Shared link
- **WHEN** a reader opens a link to the votes of a dossier
- **THEN** the main heading is the title of that bill, and "Decisions in plenary" heads the view

### Requirement: The search and the filter of the start page are told apart
The search of titles and texts SHALL stand under its own heading. The filter SHALL stand between the heading of the list and the list.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** the search comes before the heading "Dossiers" and the filter after it
