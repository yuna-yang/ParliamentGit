# legislature-import Specification

## Purpose
TBD - created by archiving change add-legislature-import. Update Purpose after archive.

## Requirements

### Requirement: Dossier pages of a legislature are read in bulk at the site's pace
A command SHALL read the dossier page of each number in a range of one legislature through the same fetcher and importer as single cases, using one fetch policy for the whole run so that the pause between requests holds. It SHALL treat HTTP 404 as a number that does not exist and continue.

#### Scenario: Gap in the numbering
- **WHEN** number 3 does not exist and numbers 4 and 5 do
- **THEN** 4 and 5 are imported

### Requirement: A dossier built by an editor is never touched
The bulk import SHALL skip a dossier that has a case file, that holds editor-declared text versions, votes, statements or speeches, or of which any earlier import read a source other than the dossier page. It SHALL repeat this check inside the transaction that writes, and write nothing when it fails there. A text stored by the bulk text command, or a version found by software, SHALL NOT by itself protect a dossier: its page is still refreshed, its texts are kept and its detected versions are rebuilt.

#### Scenario: Curated dossier
- **WHEN** the range contains a dossier with editor-declared text versions
- **THEN** no request is made for it and its records are unchanged

#### Scenario: Bulk dossier with texts
- **WHEN** the range contains a dossier whose texts came from the bulk text command
- **THEN** its page is read again and its texts and detected versions are still there

### Requirement: The run stops by itself and can be resumed
The run SHALL stop after a set number, each counted in a row, of missing numbers, of failed requests, and of pages that are not readable dossier pages; zero disables a rule. It SHALL end with a report on Ctrl-C and on a lost database connection. A dossier read within the refresh period, counted from its last read, SHALL NOT be requested again.

#### Scenario: Maintenance page
- **WHEN** the site answers every number with a page that is not a dossier page
- **THEN** the run stops after the limit and says the site may be answering with something else

#### Scenario: Second run
- **WHEN** the command is run again the same day
- **THEN** no request is made for dossiers already read

### Requirement: One unreadable page does not stop the run and is reported
A page the parser cannot read, for any reason, SHALL be kept as evidence, reported with its code and reason, and the run SHALL continue. The command SHALL write one line per number to a log file and exit with an error when any page was unreadable or any request failed.

#### Scenario: Unknown page shape
- **WHEN** the parser raises an unexpected error on one page
- **THEN** that number is reported as unreadable and the next number is read

### Requirement: Bulk reading opens no review items
An import of a dossier page by the bulk import SHALL NOT open review items.

#### Scenario: Reference to a document that was not fetched
- **WHEN** a stored text refers to a document whose text is not held and the dossier's page is refreshed in bulk
- **THEN** no review item is opened and the document's page still lists the reference as not opened

### Requirement: Stored dossier pages can be parsed again without a request
A command SHALL parse again, for every dossier of one legislature that was read in bulk, the stored copy of its dossier page with the current parser, making no request, after checking the stored bytes against their digest. When the result equals the stored records, nothing SHALL be written for that dossier. Otherwise its records SHALL be written in one transaction, in the same way as a page import, with a run that records the parser version and is marked as a re-parse.

#### Scenario: Parser corrected
- **WHEN** a stored dossier holds a status that the current parser no longer reads from its stored page
- **THEN** the dossier's status is replaced by what the current parser reads, and no request was made

#### Scenario: Second run
- **WHEN** the command is run again with nothing changed in between
- **THEN** no dossier is written, no run is recorded and every dossier is reported as unchanged

### Requirement: The re-parse reports what it changed
The command SHALL report how many dossiers changed, were unchanged and were skipped, and for each field how many dossiers changed in it. It SHALL write a log with one line per dossier examined, giving its outcome and, for a changed dossier, the values before and after of every field that changed. With its dry-run option it SHALL report the same and write nothing to the database. When no stored dossier of the legislature falls in the requested numbers, the command SHALL say so, name no log and exit with an error.

#### Scenario: Status corrected on one dossier
- **WHEN** one of three dossiers changes in its status and its submission date
- **THEN** the report says one changed and two unchanged, and counts one dossier for each of the two fields

#### Scenario: Dry run
- **WHEN** the command is run with the dry-run option on a dossier that would change
- **THEN** the change is reported and the stored records are as before

#### Scenario: Run that changes nothing
- **WHEN** the command examines three dossiers and none differs
- **THEN** the log holds three lines, each with the outcome "unchanged"

#### Scenario: Legislature with no stored dossier
- **WHEN** the command is given a legislature of which no dossier is stored
- **THEN** it ends with an error saying nothing was examined, prints no log path and leaves no log file

### Requirement: The re-parse never touches a dossier built by an editor
The re-parse SHALL skip a dossier under the same rule as the bulk import (a case file, editor-declared records, or an earlier import of any other kind of source), and SHALL check the rule again inside the transaction that writes.

#### Scenario: Curated dossier
- **WHEN** the legislature contains a dossier with a case file
- **THEN** it is counted as skipped and its records and runs are unchanged

### Requirement: A dossier the re-parse cannot handle is left unchanged and reported
A stored page the current parser refuses, a stored copy that is missing or does not match its digest, and a dossier that another import wrote between the comparison and the write SHALL each leave that dossier unchanged and be reported with its code and the reason. The command SHALL go on with the next dossier and exit with an error at the end.

#### Scenario: Stored page no longer readable
- **WHEN** the current parser refuses the stored page of one dossier
- **THEN** that dossier keeps its records, the other dossiers are handled, and the command ends with an error naming the dossier

#### Scenario: Archive file missing
- **WHEN** the stored copy of one dossier's page is not in the archive
- **THEN** that dossier keeps its records and the command ends with an error naming it

### Requirement: Only a reading of the site counts for the refresh period
The refresh period of the bulk import SHALL be counted from the latest of the stored copy's retrieval, the last run that read the site for that dossier, and the last time the scheduled refresh compared the dossier's page with the site. A run that parsed a stored copy again SHALL NOT count as a reading and SHALL NOT hide an earlier one.

#### Scenario: Re-parse after a recent reading
- **WHEN** a dossier's page was read from the site yesterday, parsed again from the stored copy today, and the bulk import runs with a 30-day refresh period
- **THEN** no request is made for it

#### Scenario: Re-parse of an old copy
- **WHEN** a dossier's page was last read from the site 40 days ago and parsed again from the stored copy today
- **THEN** the bulk import with a 30-day refresh period requests the page again

#### Scenario: Page found unchanged by the scheduled refresh
- **WHEN** a dossier's page was first read 40 days ago and the scheduled refresh found it unchanged yesterday
- **THEN** the bulk import with a 30-day refresh period makes no request for it
