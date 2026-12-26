## MODIFIED Requirements

### Requirement: Paged lists of the votes read in bulk
The JSON interface SHALL serve, by GET only and with the paging and refusals of the other lists: the votes read in bulk of a legislature, read or not, each with its questions as printed (with what of a question is not read and why, or null), the printed references with the code of the stored dossier each names or null, its counts, its status ("annulled" when the report states the vote annulled: not read, no counts, no ballots; "no-quorum" when the report states that the quorum was not reached: read, with the members who took part; null otherwise), why its names are not printed or null, the values the report prints twice for it (a list, empty when none), origin and reader version, and the stored copy of the report (order: sitting number, then vote number); the ballots of one vote as printed names with their answer (order: name as printed; empty for an electronic count, a vote not read or a vote whose names are not printed; "not found" for a vote that is not stored); and the questions that print a dossier's number, each with its vote (order: date, sitting number, position in the report). The entry of a dossier in the list of dossiers SHALL link to its votes. The index SHALL name the three lists.

#### Scenario: Following next
- **WHEN** a client reads the votes of a legislature with `page_size=3` and follows `next`
- **THEN** it receives every vote once, in the stated order

#### Scenario: Ballots of an electronic count
- **WHEN** a client asks for the ballots of an electronic count
- **THEN** the list is empty

#### Scenario: Nothing stored
- **WHEN** a client asks for the votes of a legislature of which no sitting is stored, or the ballots of a vote that is not stored
- **THEN** the answer is "not found" as JSON with an `error`
