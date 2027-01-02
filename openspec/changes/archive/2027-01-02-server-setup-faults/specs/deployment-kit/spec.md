## ADDED Requirements
### Requirement: Slow and large uploads stop at the proxy
The proxy SHALL receive the whole body of a request before it passes the request to the application, and SHALL refuse a body larger than 1 MB. It SHALL NOT limit the time an answer may take.

#### Scenario: Many unfinished forms
- **WHEN** more senders than the application has threads each send a form without finishing it
- **THEN** a page is still answered

#### Scenario: A large body
- **WHEN** a body of 2 MB is sent
- **THEN** the answer is 413

### Requirement: A server runs the code its data was made with
The first-run runbook SHALL check out a named commit, SHALL have it recorded outside the server, and the steps of a restore SHALL use the recorded commit.

#### Scenario: Main has moved on
- **WHEN** the code on the main branch is newer than the exported data
- **THEN** the commands of the runbook install the commit chosen for the server
