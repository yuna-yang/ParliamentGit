## MODIFIED Requirements

### Requirement: A report is checked by its recitals and requests
For a report that prints the text discussed, the check SHALL read the first recitals A, B, C and the requests 1, 2, 3 behind them, in Dutch and in French, by patterns of its own, and end with the last request and its list. A full stop closes a list of requests, also with a page number, a note or a closing quotation mark behind it, unless a later request still ends with a semicolon. Without a numbered section close behind, or when the requests go on behind that section, this method SHALL give no answer.

#### Scenario: The version runs on
- **WHEN** a stored version of a report goes on behind the last request into the discussion
- **THEN** the methods disagree

#### Scenario: A request that ends in "etc."
- **WHEN** a request in the middle of the list ends with a full stop and the ones behind it with semicolons
- **THEN** the run goes on to the last request
