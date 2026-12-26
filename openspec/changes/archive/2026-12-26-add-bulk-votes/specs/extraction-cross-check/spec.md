## ADDED Requirements

### Requirement: The votes read in bulk are answered a second way per sitting
For every sitting read in bulk the command `cross_check <legislature>` SHALL answer two questions by the reader's stored rows and by a second program method written without the reader's functions, which reads the stored file as plain text with regular expressions and builds no paragraphs: which votes the report numbers (the stored votes, the distinct markers in the body, the headings of the lists in the annex), and, for every vote that was read, how many members voted yes, no and abstained (the stored ballots counted, the counts printed at the vote, the counts and the names printed in the annex). There SHALL be no tolerance. A sitting without a vote that was read SHALL be stored as not comparable for the counts. The rows SHALL be stored per sitting in a table of their own, with each method's answer, version and what it shares; a sitting whose row was made from the same file and rows by the same versions SHALL NOT be computed again, and the rows of a sitting that is no longer read in bulk SHALL be removed. The checks SHALL run with a run over a whole legislature or when named, and SHALL be refused together with a dossier. The command SHALL print their totals apart, and a unit that fails SHALL be named and end the command with an error while the others are stored.

#### Scenario: Agreement
- **WHEN** a sitting's stored votes, the markers and the lists give the same five numbers
- **THEN** the row reads that three program methods agree, with each method's list

#### Scenario: A report without an annex
- **WHEN** a report marks a vote in the body and prints no list of names
- **THEN** the numbers check disagrees for that sitting and the counts check is not comparable

#### Scenario: A stored ballot differs from the file
- **WHEN** a stored ballot of a vote is missing
- **THEN** the counts check disagrees and names the vote

### Requirement: The sitting checks are shown as agreement of program methods
The page of a sitting SHALL show its two rows with the wording "program methods agree" or "the program methods disagree", each method and what the methods share, and the statement that agreement is evidence and not proof and that no person has looked. The page of checks of a legislature SHALL count the sitting checks in a table of their own and link to the sittings. Neither SHALL use the word "verified".

#### Scenario: Sitting page
- **WHEN** the checks of a sitting are stored
- **THEN** its page shows both questions with the verdict in those words and the methods
