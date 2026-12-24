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
