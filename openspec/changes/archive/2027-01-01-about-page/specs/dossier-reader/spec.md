## REMOVED Requirements

### Requirement: The notice of a trial version
**Reason**: the owner wants the notice once, on the About page.
**Migration**: none; a line `TRIAL_NOTICE` left in `.env` is ignored.

## ADDED Requirements

### Requirement: The About page
The site SHALL have a page `/about/`, linked in the footer of every page for readers. It SHALL say once that this is a trial version, no official site of the Chamber, limited to the current term, with texts read by software that contain errors, and that the official PDF is to be checked before quoting. No other page, file, feed or data answer SHALL say that this is a trial version.

#### Scenario: The page is opened
- **WHEN** a reader follows "About" in the footer
- **THEN** the notice stands there once, with the links to the corrections and the error report

#### Scenario: Any other address
- **WHEN** another page, a CSV file, a feed, an XML document or a JSON answer is asked for
- **THEN** nothing the site itself writes there contains the word "trial"

### Requirement: What the About page tells beside the notice
The page SHALL say what the site does and where its data comes from, and link to the corrections and the error report. It SHALL show `SITE_CONTACT` when that is set and otherwise name nobody.

#### Scenario: No contact is set
- **WHEN** `SITE_CONTACT` is empty
- **THEN** the page has no line about who is responsible and says that reporting an error is not open yet

### Requirement: An unknown address gets a page of the site
An address that leads to no page SHALL be answered with status 404 and a page of the site that links to the dossiers and the search.

#### Scenario: Unknown dossier
- **WHEN** the address of a dossier the site does not hold is opened
- **THEN** the answer has status 404 and links to the dossiers and the search
