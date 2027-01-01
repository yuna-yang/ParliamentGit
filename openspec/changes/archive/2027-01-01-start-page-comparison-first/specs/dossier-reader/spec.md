## ADDED Requirements

### Requirement: The start page opens with the comparison
The first page of the unfiltered list SHALL open with a heading and a sentence that say the site shows how a bill changed. It SHALL link to the list of all dossiers with a comparison when one is stored, and to the overview of the newest legislature with counted changes, ordered by changed paragraphs, when there are such counts. The list of dossiers SHALL follow under its own heading. A filtered list and every later page SHALL have no opening.

#### Scenario: First visit
- **WHEN** a reader opens the start page without a filter
- **THEN** it opens with the heading about how a bill changed, and the list of dossiers follows

#### Scenario: Filtered list or later page
- **WHEN** the reader filters the list or opens its second page
- **THEN** the page is headed “Dossiers” and shows no examples

### Requirement: Example bills on the start page
The opening of the start page SHALL show up to three example bills of the Chamber, each with one fact and a link to the comparison of the two versions that show it. It SHALL NOT say who made the change or why. An example SHALL be shown only when both versions are stored.

#### Scenario: Example stored with a comparison
- **WHEN** both versions named by an example are stored
- **THEN** the example leads to the comparison of those two versions, also after a later version is stored

#### Scenario: Example not stored
- **WHEN** the dossier of an example is not stored, or one of its two versions is not
- **THEN** that example is not shown and the page answers normally
