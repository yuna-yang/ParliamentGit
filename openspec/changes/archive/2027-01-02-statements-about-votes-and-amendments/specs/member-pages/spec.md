## ADDED Requirements
### Requirement: A remark printed after a vote is named beside the ballot
A ballot on a member's page SHALL say that the report prints a remark after the vote when one is stored, whatever else is said of the vote.

#### Scenario: The report corrects an answer
- **WHEN** the report prints after a vote that the member voted otherwise
- **THEN** the member's ballot carries the note and links to the vote

### Requirement: Persons on no author line can be found
The members page SHALL list, apart from the members, the persons of the stored roster who are on no author line with a profile link, and its search and the filter of the start page SHALL find them by name.

#### Scenario: A minister
- **WHEN** a reader searches the name of a person whom only the register and the votes name
- **THEN** the answer links to that person's page
