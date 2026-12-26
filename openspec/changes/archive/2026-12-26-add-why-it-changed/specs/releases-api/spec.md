## ADDED Requirements

### Requirement: Paged lists of the passages and the committee vote sentences of a dossier
The JSON interface SHALL offer, per dossier and paged as the other lists, the stored passages with their printed text block by block, whose numbering they follow and why, the vote sentences in them, the address of their page, the reader version, origin "software" and the source; and the vote sentences of the dossier's committee reports, as printed, with the heading they stand under. The index of the interface SHALL list both, and a dossier's links SHALL name them.

#### Scenario: Paged
- **WHEN** a client asks for the committee vote sentences of a dossier with a page size of 2
- **THEN** it receives 2 entries and the address of the next page
