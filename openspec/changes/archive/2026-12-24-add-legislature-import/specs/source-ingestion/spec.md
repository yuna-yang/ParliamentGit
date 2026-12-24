## ADDED Requirements

### Requirement: A main document printed as not available is accepted without a link
When the dossier page prints "(niet beschikbaar)" for the Chamber's main document and gives no link, the parser SHALL record the document without an address and with that note. A main document with neither a link nor that note SHALL still be refused.

#### Scenario: 56K0004
- **WHEN** the main document row reads "56K0004001 (niet beschikbaar)"
- **THEN** the dossier is imported and the document has no PDF address
