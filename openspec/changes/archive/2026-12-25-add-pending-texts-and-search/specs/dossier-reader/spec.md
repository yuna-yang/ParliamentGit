# Spec Delta

## ADDED Requirements

### Requirement: The site leads to the search and the topics
The header of every page SHALL link to the search and to the topics. The start page SHALL offer the search of titles and texts as its own form, and SHALL keep the filter of its list by words of the title or a dossier number.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** a form sends a query to the search page, and the list can still be filtered by title words

### Requirement: The dossier overview shows the printed descriptors
The overview of a dossier SHALL show the Eurovoc main descriptor, the descriptors and the free keywords exactly as the dossier page prints them, when it prints them, and SHALL link the main descriptor to its topic page.

#### Scenario: Dossier with a main descriptor
- **WHEN** the dossier page prints a main descriptor
- **THEN** the overview shows it as a link to the topic page of that descriptor
