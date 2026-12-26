## ADDED Requirements

### Requirement: The files give the outcome of each printed name, and the roster
The amendments file SHALL give, for each signature line in the order of `signed_printed` and separated the same way, the key of the person the line was joined to (empty when none), the outcome (matched, ambiguous, government, not-a-name, none; empty before the names were matched) and the reason, and the version of the rules. The ballots file SHALL give for each ballot the key, the outcome and the reason of its printed name. The outcomes SHALL be read once per file, not once per row. A file `roster.csv` SHALL give one row per name form of a person in a legislature with its source, the person's keys and the stored copy that prints it, and a file `register_lines.csv` one row per line of the member register with the label, begin and end as printed and the stored answer; its description SHALL say that the service calls its data test data and that a row says what it printed, not which group a person belongs to. No file SHALL hold other data about a person.

#### Scenario: Signature lines of one amendment
- **WHEN** an amendment is signed "Cor Van Tester (Groep A); Bea Sampel (Groep A); De minister van Justitie, Dan Sample" and the names were matched
- **THEN** its row gives the keys "00972; ; " and the outcomes "matched; none; government"
