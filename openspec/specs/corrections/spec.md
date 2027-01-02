# corrections Specification

## Purpose
TBD - created by archiving change add-corrections-and-reports. Update Purpose after archive.

## Requirements

### Requirement: Readers can report an error from any page
Every page SHALL link to a report form and pass its own address, including the query string. The form SHALL accept a page of this site, a message of 15 to 4000 characters and an optional e-mail address, and SHALL store an accepted report for editors only.

#### Scenario: Report from a comparison
- **WHEN** a reader follows the footer link on a comparison page and sends a valid message
- **THEN** the report is stored with that page's full address and the reader sees a confirmation

#### Scenario: Address of another site
- **WHEN** the page given is not a path of this site
- **THEN** the report is refused with an explanation, and a page passed in the link is ignored

### Requirement: Refused reports are explained and store nothing
An invalid report SHALL be answered with status 400, a summary that links to each failing field, and each message tied to its field; the page title SHALL say the report was not sent. A body over 65,536 bytes SHALL be refused with status 413 without being parsed or echoed. A report over the hourly limit SHALL be answered with status 429 and keep the reader's text in the form.

#### Scenario: Too short
- **WHEN** the message has fewer than 15 characters
- **THEN** status 400, nothing stored, and the message field is marked invalid and described by its error

#### Scenario: Limit reached and reopened
- **WHEN** the hourly limit of unsettled reports is reached and an editor then settles them
- **THEN** the next report is refused before, and accepted after

### Requirement: Automated submissions are dropped silently
A submission that fills the hidden trap field SHALL be answered like a success and SHALL store nothing, whatever else it contains.

#### Scenario: Trap filled
- **WHEN** the trap field has any value
- **THEN** the answer is the confirmation page and no report exists

### Requirement: The reader is told what happens to the report, and it happens
The form SHALL name who receives the report, the purpose, what is stored, the periods after which the reply address and the report are erased, the cookie it sets, and where to complain. Without a configured contact the form SHALL be closed and collect nothing. A settled report SHALL NOT keep a reply address by any write path. A command SHALL erase reply addresses and delete reports after the stated periods.

#### Scenario: No contact configured
- **WHEN** `SITE_CONTACT` is empty
- **THEN** the page says reports cannot be sent, shows no form, sets no cookie, and a POST is answered 503

#### Scenario: Settled by a bulk update
- **WHEN** a report with a reply address is given another status without clearing the address
- **THEN** the database refuses the write

#### Scenario: Purge
- **WHEN** the purge command runs
- **THEN** reply addresses older than the first period are emptied and reports older than the second are deleted

### Requirement: Corrections are public and reports are not
`/corrections/` SHALL list every correction newest first with what the site said, what it says now, the date, and whether it was found through a reader's report. It SHALL never show a report's text or address, and its statement about a reader's report SHALL NOT change when that report is erased. Quoted text in Dutch, French or German SHALL carry its language.

#### Scenario: Report erased later
- **WHEN** a correction's report is deleted
- **THEN** the entry still says it was found through a reader's report

### Requirement: Editors cannot alter a reader's words
At the review desk the page, message and address of a report SHALL be read-only, reports SHALL NOT be creatable there, and the desk SHALL require login.

#### Scenario: Edit attempt
- **WHEN** an editor posts a changed message
- **THEN** only status and note change

### Requirement: The form names the copies in the backups
The form SHALL say that encrypted backups can hold a copy of a report for up to a year after it is erased from the site.

#### Scenario: The form is open
- **WHEN** a reader opens the form
- **THEN** the notice names the backups beside the periods of erasure
