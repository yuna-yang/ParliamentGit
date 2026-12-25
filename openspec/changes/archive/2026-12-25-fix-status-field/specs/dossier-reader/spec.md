## ADDED Requirements

### Requirement: A re-parse is not presented as a reading of the site
When the last run of a dossier parsed its stored copy again and read nothing from the site, the overview SHALL say that the stored copy was read again on that date, beside the unchanged date on which the copy was taken from the official site. It SHALL NOT present that date as a reading of the site.

#### Scenario: Dossier corrected by a re-parse
- **WHEN** a dossier's page was fetched on one day and its stored copy parsed again on a later day
- **THEN** the overview gives the first day as the retrieval date and says the stored copy was read again on the later day
