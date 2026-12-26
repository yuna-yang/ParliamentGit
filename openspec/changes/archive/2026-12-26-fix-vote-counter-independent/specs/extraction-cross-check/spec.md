## MODIFIED Requirements

### Requirement: The votes read in bulk are answered a second way per sitting
For every sitting read in bulk the command `cross_check <legislature>` SHALL answer two questions by the reader's stored rows and by a second program method written without the reader's functions, patterns or lists of labels, which reads the stored file as plain text, builds no paragraphs and compares each line in a normal form of its own (no spaces, accents folded, lower case), knowing a marker as a bracketed line of two label words in either order with a number and a heading of the annex as two label words joined by any dash in either order, ":" and a number, with a status in brackets: which votes the report numbers (the stored votes, the distinct markers in the body, the headings of the lists in the annex; and for each vote how often the body marks it and how many of those markers carry an earlier result over, whether the annex heads it, its form where the body or the annex states one, and the numbers from 1 to the highest without a gap, an annulled vote printed in the annex being no gap; a sign of a vote held that no marker numbers SHALL be listed and SHALL make the row disagree), and, for every vote that was read, how many members voted yes, no and abstained (the stored ballots counted, the counts printed at the vote, the counts and the names printed in the annex). There SHALL be no tolerance. A sitting without a vote that was read SHALL be stored as not comparable for the counts. The rows SHALL be stored per sitting in a table of their own, with each method's answer, version and what it shares; a sitting whose row was made from the same file and rows by the same versions SHALL NOT be computed again, and the rows of a sitting that is no longer read in bulk SHALL be removed. The checks SHALL run with a run over a whole legislature or when named, and SHALL be refused together with a dossier. The command SHALL print their totals apart, and a unit that fails SHALL be named and end the command with an error while the others are stored.

#### Scenario: Agreement
- **WHEN** a sitting's stored votes, the markers and the lists give the same five numbers, each vote marked as often as the reader stored questions, listed in the annex where the reader read a line, and of the same form
- **THEN** the row reads that three program methods agree, with each method's list

#### Scenario: A report without an annex
- **WHEN** a report marks a vote in the body and prints no list of names
- **THEN** the numbers check disagrees for that sitting and the counts check is not comparable

#### Scenario: A stored ballot differs from the file
- **WHEN** a stored ballot of a vote is missing
- **THEN** the counts check disagrees and names the vote

#### Scenario: A marker printed otherwise
- **WHEN** a vote is carried over to further questions with markers "(Vote/stemming 61)" that the reader does not know
- **THEN** the numbers check disagrees and says, for that vote, how many markers the reader stored and how many the second reading finds

#### Scenario: A heading the reader did not find
- **WHEN** the annex heads an electronic count "Comptage électronique – Elektronische telling: 2" and the reader read no line for vote 2 in the annex
- **THEN** the numbers check disagrees for vote 2

#### Scenario: An annulled vote and a gap
- **WHEN** the annex heads vote 43 "Naamstemming - Vote nominatif: 43 (geannuleerd/annulé)" and no method finds a vote 2
- **THEN** vote 43 is listed as annulled and is no gap, and 2 is named as missing from the series

#### Scenario: The check is independent of the reader
- **WHEN** the source of the second reading is inspected
- **THEN** it imports nothing from the vote reader and contains none of its patterns
