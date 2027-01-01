## ADDED Requirements

### Requirement: The start page opens with the comparison
The first page of the unfiltered list SHALL open with a heading and a sentence that say the site shows how a bill changed. It SHALL link to the compared dossiers of the newest legislature that has any, ordered by changed paragraphs, and to the list of all dossiers with a comparison; without a stored comparison it SHALL show neither link. The list of dossiers SHALL follow under its own heading. A filtered list and every later page SHALL have no opening.

#### Scenario: First visit
- **WHEN** a reader opens the start page without a filter
- **THEN** it opens with the heading about how a bill changed, and the list of dossiers follows

#### Scenario: Filtered list or later page
- **WHEN** the reader filters the list or opens its second page
- **THEN** the page is headed “Dossiers” and shows no examples

### Requirement: Example bills on the start page
The opening of the start page SHALL show up to three example bills that link to their comparison, each with one fact that the comparison shows. It SHALL NOT say who made the change or why. An example SHALL be shown only when its dossier is stored with at least two text versions.

#### Scenario: Example stored with a comparison
- **WHEN** the dossier of an example is stored with two text versions
- **THEN** the example leads to the comparison of that bill

#### Scenario: Example not stored
- **WHEN** the dossier of an example is not stored, or only one version of its text was found
- **THEN** that example is not shown and the page answers normally
