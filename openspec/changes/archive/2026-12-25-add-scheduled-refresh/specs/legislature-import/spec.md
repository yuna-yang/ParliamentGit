## MODIFIED Requirements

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
