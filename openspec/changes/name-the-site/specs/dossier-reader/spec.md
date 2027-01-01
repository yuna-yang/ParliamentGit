## ADDED Requirements

### Requirement: The name of the site
Every page for readers, the page for an unknown address included, SHALL name the site "Belgian Law Diff" in its header and its title, and the header SHALL say that it shows bills of the federal Chamber. Feeds and references SHALL use the same name. No page, feed or data answer SHALL use the earlier name "Parliament Git"; identifiers that other software reads (the XML namespace, the release format) keep their value.

#### Scenario: A reader opens any page
- **WHEN** a page for readers is opened, or an address the site does not know
- **THEN** its header and its title carry "Belgian Law Diff"

#### Scenario: A reader copies a reference
- **WHEN** a reference to a paragraph, a change or a vote is copied
- **THEN** it names "Belgian Law Diff" and its key begins with `belgianlawdiff-`
