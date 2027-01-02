## ADDED Requirements
### Requirement: The status the Chamber prints stands first
The overview of a dossier SHALL show, before the dates, every status label its page prints, as printed, with the day the page was read, and the meaning in English where the words are known. A page that prints no status SHALL be said to print none.

#### Scenario: A withdrawn bill
- **WHEN** the Chamber's page prints "INGETROKKEN KAMER"
- **THEN** the overview shows that label and "withdrawn, Chamber" above the dates

### Requirement: The day the data was read
The start page, the About page, the overview of a legislature and the downloads page SHALL give the first and the last day on which the stored dossier pages were last read from the Chamber's site, computed from the stored readings, and SHALL say that later publications may be missing.

#### Scenario: All pages read on one day
- **WHEN** every stored dossier page was read on 24 December 2026
- **THEN** these pages name that one day
