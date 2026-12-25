## MODIFIED Requirements

### Requirement: Terms of reuse
The downloads page SHALL state that official acts carry no copyright in Belgium and that the files are this site's reading of them, and SHALL show the licence of the site's own compilation from configuration and say that it covers the files, the JSON interface, the feeds and the data dictionary. When the configuration names no licence, the licence SHALL be CC BY 4.0 with its address; a deployment MAY name another licence, or state that none is chosen, in which case the page SHALL say that the publisher has not chosen a licence yet. The repository SHALL hold a file that says what the licence covers and what it does not.

#### Scenario: No licence configured
- **WHEN** the page is opened on a site with no licence configured
- **THEN** it names CC BY 4.0 with a link to the licence

#### Scenario: Licence set to none
- **WHEN** the page is opened on a site whose configuration sets the licence name to nothing
- **THEN** it says the licence is not yet chosen by the publisher

#### Scenario: Another licence
- **WHEN** the configuration names another licence without an address
- **THEN** the page names that licence and links nowhere
