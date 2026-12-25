## ADDED Requirements

### Requirement: Stored dossier pages can be parsed again without a request
A command SHALL parse again, for every dossier of one legislature that was read in bulk, the stored copy of its dossier page with the current parser, making no request, after checking the stored bytes against their digest. When the result equals the stored records, nothing SHALL be written for that dossier. Otherwise its records SHALL be written in one transaction, in the same way as a page import, with a run that records the parser version and is marked as a re-parse.

#### Scenario: Parser corrected
- **WHEN** a stored dossier holds a status that the current parser no longer reads from its stored page
- **THEN** the dossier's status is replaced by what the current parser reads, and no request was made

#### Scenario: Second run
- **WHEN** the command is run again with nothing changed in between
- **THEN** no dossier is written, no run is recorded and every dossier is reported as unchanged

### Requirement: The re-parse reports what it changed
The command SHALL report how many dossiers changed, were unchanged and were skipped, and for each field how many dossiers changed in it. It SHALL write one line per changed dossier with the values before and after. With its dry-run option it SHALL report the same and write nothing to the database.

#### Scenario: Status corrected on one dossier
- **WHEN** one of three dossiers changes in its status and its submission date
- **THEN** the report says one changed and two unchanged, and counts one dossier for each of the two fields

#### Scenario: Dry run
- **WHEN** the command is run with the dry-run option on a dossier that would change
- **THEN** the change is reported and the stored records are as before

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
The refresh period of the bulk import SHALL be counted from the latest of the stored copy's retrieval and the last run that read the site for that dossier. A run that parsed a stored copy again SHALL NOT count as a reading and SHALL NOT hide an earlier one.

#### Scenario: Re-parse after a recent reading
- **WHEN** a dossier's page was read from the site yesterday, parsed again from the stored copy today, and the bulk import runs with a 30-day refresh period
- **THEN** no request is made for it

#### Scenario: Re-parse of an old copy
- **WHEN** a dossier's page was last read from the site 40 days ago and parsed again from the stored copy today
- **THEN** the bulk import with a 30-day refresh period requests the page again
