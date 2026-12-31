## ADDED Requirements

### Requirement: Misprinted signatures are signatures
Right under the date of a members' bill, a block with one name per line SHALL be read as its signatures when every line is a name with at least one bracket and at least one line is a name with its party in brackets. A dating line SHALL be read with a full stop or a comma behind the year.

#### Scenario: A missing bracket
- **WHEN** the names under a bill are "Ann Example (cd&v)" and "Bea Sample (cd&v"
- **THEN** the version ends before the date above them

### Requirement: A dating line inside the stored range is no text
Where the date of one language is stored before the last paragraph of the other, the version's text in each language SHALL leave that line out, in every page, comparison, count and download that gives the text.

#### Scenario: Columns stored one behind the other
- **WHEN** the last page is stored as the Dutch article, "2 september 2024", the French article and "2 septembre 2024"
- **THEN** the Dutch text ends with the Dutch article and the French text with the French one
