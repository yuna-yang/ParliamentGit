# scheduled-refresh Specification

## Purpose
The run that keeps a legislature up to date with the Chamber's site (`manage.py refresh`, started by hand or by a nightly timer): what it asks the site for and within which limit of requests, when a page counts as unchanged, how each change is recorded from the stored rows, what happens when a step fails, the record of every run, the lock that keeps two runs apart, the check-in to a monitoring service, and the pages that show readers what changed.

## Requirements

### Requirement: One command refreshes a legislature within a budget of requests
A command SHALL, for one legislature of which dossiers are stored, go through these steps in order: texts owed from an earlier run; dossier numbers that are not stored; stored dossiers that are not final. It SHALL make every request through the bounded fetcher with one fetch policy for the whole run, and SHALL make no more requests in one run than a configured maximum (`REFRESH_MAX_REQUESTS`, default 600), counting pages and documents alike. Reaching the maximum SHALL end the run without an error. The command SHALL refuse a legislature of which no dossier is stored.

#### Scenario: Budget reached
- **WHEN** five open dossiers are stored and the run may make two requests
- **THEN** exactly two requests are made, the run says the limit was reached, and it ends without an error

#### Scenario: Mistyped legislature
- **WHEN** the command is given a legislature of which no dossier is stored
- **THEN** it ends with an error, makes no request and records no run

### Requirement: Final dossiers are not asked for again
A stored dossier SHALL be final, and SHALL NOT be requested by the refresh, only when its status as printed is one of: the single line `VERWORPEN KAMER`, `INGETROKKEN KAMER` or `ZONDER VOORWERP KAMER`; or `AANGENOMEN KAMER`, alone or followed by exactly one of `AANGENOMEN SENAAT` and `BEEINDIGD SENAAT`, together with a printed date of publication in the Official Gazette. Every other dossier SHALL stay a candidate, including one whose page prints no status, one adopted and not yet published, and one whose status is not in this list.

#### Scenario: Rejected bill
- **WHEN** a stored dossier prints the status `VERWORPEN KAMER`
- **THEN** the refresh makes no request for it

#### Scenario: Adopted and not published
- **WHEN** a stored dossier prints `AANGENOMEN KAMER` and no Gazette date
- **THEN** the refresh requests its page

#### Scenario: No status printed
- **WHEN** a stored dossier's page prints no status
- **THEN** the refresh requests its page

#### Scenario: Status not in the list
- **WHEN** a stored dossier prints `KANDIDAAT AANGENOMEN KAMER`
- **THEN** the refresh requests its page

### Requirement: Open dossiers are revisited oldest first
Among the dossiers that are not final, the refresh SHALL request first the one whose page was compared with the site longest ago, a dossier never compared by a refresh coming before all others. It SHALL record for each dossier when its page was last compared, and SHALL print in how many runs of the same size every open dossier is revisited.

#### Scenario: Two runs with a small budget
- **WHEN** four open dossiers are stored and two runs are made that may each request two pages
- **THEN** the second run requests the two dossiers the first did not

### Requirement: Numbers that are not stored are asked for
The refresh SHALL request the page of each number that is not stored within a configured distance below the highest stored number, and then of each number above it until a configured count of numbers in a row does not exist. A number whose page exists SHALL be imported like any dossier page read in bulk.

#### Scenario: New dossier
- **WHEN** the highest stored number is 3 and the site now has a page for number 4
- **THEN** dossier 4 is stored and one change event of the kind "new dossier" is recorded for it

#### Scenario: Number below the highest that got its page later
- **WHEN** numbers 1 and 3 are stored and the site now has a page for number 2
- **THEN** dossier 2 is stored

### Requirement: An unchanged page adds nothing
When the content digest of a fetched page equals that of the dossier's stored copy, the refresh SHALL store no snapshot, record no import run, write no dossier record and record no change event. It SHALL record only when the page was compared. When a fetched page differs from the stored copy in bytes and every record the parser reads in it equals the dossier's stored rows, the refresh SHALL keep the fetched copy as a snapshot and SHALL likewise record no import run, write no dossier record and record no change event.

#### Scenario: Page printed differently with the same records
- **WHEN** the site serves a page that differs from the stored copy in a comment only
- **THEN** one snapshot is added, the numbers of import runs and change events are as before, the dossier still points to the copy its records were read from, and its time of comparison is set

#### Scenario: Unchanged page
- **WHEN** the site serves the same page as the stored copy, with a different per-request script appended
- **THEN** the numbers of snapshots, import runs and change events are as before and the dossier's time of comparison is set

#### Scenario: Second run right after the first
- **WHEN** a run recorded changes and a second run starts immediately with the site unchanged
- **THEN** the second run records no change event

### Requirement: A changed page is written, its texts are read and its versions found
When the records read in a fetched page differ from the dossier's stored rows, the refresh SHALL store the page as a new snapshot and write the dossier's records through the same code as a page import, one dossier per transaction. It SHALL then obtain and read the documents that print a version of the dossier's text (the main document and each adopted text, under the rule of the bulk text step) that hold no text yet, and the versions found by software SHALL be rebuilt. When the code that counts changed paragraphs per dossier is installed, the refresh SHALL run it for the dossiers it touched, and otherwise SHALL say in the run's record that the step is not installed.

#### Scenario: Adopted text newly listed
- **WHEN** a stored dossier's page now also lists an adopted text
- **THEN** the page is written, the main document and the adopted text are requested and their text stored, and the dossier has versions found by software

### Requirement: A dossier built by an editor is never touched by the refresh
The refresh SHALL skip a dossier under the same rule as the bulk import (a case file, editor-declared records, or an earlier import of another kind of source), make no request for it, and check the rule again inside the transaction that writes.

#### Scenario: Dossier with a case file
- **WHEN** an open dossier has a case file
- **THEN** no request is made for it and its records are unchanged

### Requirement: What changed is recorded from the stored rows
For every write the refresh makes, it SHALL compare the dossier's stored rows before and after the write and record one change event per difference, in the same transaction as the write: a new dossier; a document newly listed; a changed status; a milestone date that was empty and is now printed; a calendar line newly printed; a text stored for a document that had none or had one from another copy (the same copy read again by a newer extractor is no event, nor is a version that changes with it); a version found; a version changed or no longer found; and one event of the kind "other change on the dossier page" holding every remaining difference of that write. Each event SHALL hold the dossier, the kind, what it concerns, the values before and after as stored, the snapshot that shows it, the run and the time of detection. No event SHALL be created from anything but such a comparison.

#### Scenario: Status changed
- **WHEN** a dossier stored with the status `HANGEND KAMER` now prints `AANGENOMEN KAMER`
- **THEN** exactly one event of the kind "status changed" is recorded, with `HANGEND KAMER` before, `AANGENOMEN KAMER` after and the new page snapshot

#### Scenario: Document newly listed
- **WHEN** the page now lists a document 002 that was not stored
- **THEN** one event of the kind "new document listed" names document 002 with its type as printed

#### Scenario: Change that fits no other kind
- **WHEN** only the title of a dossier changed on the page
- **THEN** one event of the kind "other change on the dossier page" holds the title before and after

### Requirement: A change of software creates no event
Reading stored pages again with a newer parser, and finding versions again with a newer finder, SHALL NOT create change events. When the refresh meets a changed page for a dossier whose stored rows were made by an older parser, it SHALL first read the stored copy again as the re-parse does, without an event, and SHALL bring the versions found by software up to the current finder before comparing. When the current parser refuses the stored copy, the refresh SHALL leave the dossier as it is and report it.

#### Scenario: Re-parse
- **WHEN** stored pages are read again with the re-parse command and a dossier's records change
- **THEN** no change event is recorded

#### Scenario: Changed page of a dossier stored by an older parser
- **WHEN** a dossier's stored rows differ from what the current parser reads in its stored copy, and the page at the site has one more calendar line
- **THEN** the only event recorded is the calendar line

### Requirement: A failed step stops that dossier only, and is reported
A page the parser refuses, a request that fails, a document whose text cannot be read or obtained, a dossier whose changed paragraphs cannot be counted, and a write after which the stored documents or calendar lines do not match what was parsed SHALL each leave that dossier's or document's records as they were, keep the saved copy, open a review item that names the dossier or document and the reason, and be listed in the run's record; the run SHALL continue with the next dossier. A configured count of failed requests in a row, or of unreadable pages in a row, SHALL stop the fetching steps. The command SHALL exit with an error when anything failed or the run was stopped for trouble. A review item opened this way SHALL be marked as gone by the refresh when the same step later succeeds.

#### Scenario: Parser refuses one page
- **WHEN** the changed page of one of three open dossiers cannot be parsed
- **THEN** that dossier's records and events are as before, its page is kept as a snapshot, a review item names it, the other two are handled, and the command ends with an error

#### Scenario: The page is readable again
- **WHEN** a later run reads that dossier's page without trouble
- **THEN** the review item is marked as gone

### Requirement: Every run leaves one record
Each run SHALL write one record with its start, its end, its last sign of life, the requests made, counts per step, the problems met, what stopped it and the error if any. The records SHALL be listed on the review desk and SHALL NOT be editable there. One line per dossier or document handled SHALL be written to a log file.

#### Scenario: Run with nothing to do
- **WHEN** a run finds every page unchanged
- **THEN** its record has an end, the number of requests made, a count of unchanged pages and no error

### Requirement: Two runs cannot overlap
The system SHALL allow one refresh run without an end at a time, for all legislatures, enforced by the database on PostgreSQL and on SQLite. A second run SHALL end with an error that gives the start and the last sign of life of the open run, make no request and write nothing. An explicit option SHALL close an open run that did not end by itself, record that an operator did so, and refuse while the open run gave a sign of life in the last ten minutes. An open run SHALL never be closed without that option.

#### Scenario: Second run while one is open
- **WHEN** a run is open and the command is started again
- **THEN** it ends with an error naming the age of the open run and makes no request

#### Scenario: Clearing a crashed run
- **WHEN** an open run last gave a sign of life an hour ago and the command is run with the option to clear it
- **THEN** that run gets an end and a note that an operator closed it, and the next run starts

#### Scenario: Clearing a run that is alive
- **WHEN** an open run gave a sign of life a minute ago and the command is run with the option to clear it
- **THEN** the command refuses and the run stays open

### Requirement: A check-in monitor is told that a run started and how it ended
When `REFRESH_CHECKIN_URL` is set, the command SHALL request that address followed by `/start` when it begins, and at the end the address itself after a run without failure or the address followed by `/fail` otherwise, including when another run holds the lock. The requests SHALL go through a client of their own that accepts only the configured host over https on the default port, follows no redirect, waits at most ten seconds, and sends nothing about the run or the operator. The address SHALL be refused when it is not https or names a host that sources are fetched from. A check-in that fails SHALL be reported on the error output and SHALL NOT change the run or its exit status. When the setting is empty no request SHALL be made.

#### Scenario: Successful run
- **WHEN** the setting holds an address and a run ends without failure
- **THEN** the address with `/start` and then the address itself were requested

#### Scenario: Failed run
- **WHEN** a run ends with a failed step
- **THEN** the address with `/fail` was requested

#### Scenario: Monitor unreachable
- **WHEN** the check-in requests fail
- **THEN** the run is carried out and ends as it would have without them

#### Scenario: Address on a source host
- **WHEN** the setting names `https://www.dekamer.be/x` or an `http://` address
- **THEN** the address is refused and no request is made to it

### Requirement: Readers can see what changed
The site SHALL offer a page of recent changes, newest first, fifty to a page, that can be filtered by kind and by dossier, and a page of the changes found by the last finished run that says when that run ended, how many pages it compared and whether it met problems. Each change SHALL show its dossier, what changed with the values before and after as printed, when it was detected, and the snapshot that shows it. A version found by software SHALL be shown with the statement that no editor checked it. An unknown parameter or kind SHALL be refused.

#### Scenario: Filter by kind
- **WHEN** the page of recent changes is opened with the kind "status changed"
- **THEN** only status changes are listed

#### Scenario: Paging
- **WHEN** sixty changes are stored
- **THEN** the first page lists fifty and links to a second page with ten

#### Scenario: Last run found nothing
- **WHEN** the last finished run recorded no change
- **THEN** the page says so and gives the number of pages compared
