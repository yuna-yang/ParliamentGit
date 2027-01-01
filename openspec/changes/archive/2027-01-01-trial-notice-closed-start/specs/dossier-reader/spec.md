## ADDED Requirements

### Requirement: The notice of a trial version
When the deployment sets `TRIAL_NOTICE=1`, every page for readers, the one for an unknown address included, SHALL print one notice above its content: a trial version, no official site of the Chamber, texts read by software with errors in them, check the official PDF before quoting. Without the setting no page SHALL print it. A value other than 0 or 1 SHALL stop the start.

#### Scenario: Switched on
- **WHEN** the setting is 1 and any page is opened
- **THEN** the notice stands once, above the content of the page

#### Scenario: Unknown address
- **WHEN** the setting is 1 and an address that leads to no page is opened
- **THEN** the answer has status 404, links to the dossiers and the search, and prints the notice

#### Scenario: Data and bare errors
- **WHEN** the setting is 1 and JSON, CSV, XML or a feed is asked for, or an error 400, 403 or 500 occurs
- **THEN** the answer is as without the setting

#### Scenario: Not set
- **WHEN** the setting is left out
- **THEN** no page prints the notice
