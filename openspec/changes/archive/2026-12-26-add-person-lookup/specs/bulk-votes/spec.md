## MODIFIED Requirements

### Requirement: Origin and printed remarks
A vote read in bulk SHALL carry the origin "software" and the version of the reader; the roll calls of case files SHALL keep the origin "editor". A note the report prints after a vote about how a member voted or meant to vote SHALL be stored and shown as printed and SHALL NOT change any ballot. A note in brackets SHALL be taken for a vote only when it stands right after that vote: within a fixed number of paragraphs after its counts and before the next numbered speech. A note of that kind printed anywhere else SHALL be attached to no vote and listed with the sitting as text the reader could not place. A name SHALL be stored as printed for the legislature; it SHALL NOT be joined to a political group. After `match_names` a name SHALL link to a person's page only where the person lookup joined the printed text to exactly one person of the legislature, and the list SHALL say that such a link was made by software and not checked by an editor; every other name SHALL be shown as printed.

#### Scenario: Printed remark
- **WHEN** the report prints after vote 2 that a member voted as her group
- **THEN** the remark is shown with vote 2 as printed, with the statement that it is not applied, and the ballots are those of the printed list

#### Scenario: A bracket many speeches later
- **WHEN** fourteen speeches after vote 1 the report prints "(Over de motie wordt later gestemd.)"
- **THEN** vote 1 has no remark from it, and the sentence is listed with the sitting as not placed

#### Scenario: Matched name under a vote
- **WHEN** the names were matched and the annex prints "Van Tester Cor", the name of exactly one person, and "Sample", which two persons fit
- **THEN** the first name links to the person's page and the second is shown as printed without a link
