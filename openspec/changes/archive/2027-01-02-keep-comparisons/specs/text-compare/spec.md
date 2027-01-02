## ADDED Requirements

### Requirement: A comparison is not made again for every request
A web process SHALL keep the comparisons it made last and SHALL answer from them while the paragraphs of both versions are the same. A kept comparison SHALL give the same rows and counts as a new one, and SHALL NOT be used once the stored paragraphs of either version differ.

#### Scenario: A second change opened
- **WHEN** a reader opens another change of a comparison the process just made
- **THEN** the two versions are not compared again

#### Scenario: A version stored again
- **WHEN** a version is stored again with other paragraphs
- **THEN** the next request compares the new paragraphs
