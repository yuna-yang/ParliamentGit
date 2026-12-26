## ADDED Requirements

### Requirement: Who put a sheet forward is answered a second way
`cross_check` SHALL compare, for every amendment sheet whose amendments are stored, the persons the sheet's signature lines were joined to by `match_names` with the authors the dossier page lists for that sheet as a document: by the member key on the line, and only for a line without a key by the same rules of the person lookup; the line of the government SHALL count as the government. The methods SHALL agree when both name the same persons and both or neither name the government, with no tolerance. A side SHALL give no answer when one of its names could not be joined to exactly one person or when it has no line; the sheet SHALL NOT be compared when the dossier page lists persons no signature line names while an amendment of the sheet has no signature line read. A signature line without a stored outcome SHALL keep its side from answering. The check SHALL say what the methods share (the roster, and the rules for a page line without a key) and SHALL be shown as agreement of program methods, never as verified.

#### Scenario: Agreement
- **WHEN** the signature lines name Cor Van Tester and Dan Sample and the dossier page lists the same two
- **THEN** the row says that both name the same 2 persons

#### Scenario: Government
- **WHEN** a sheet is signed "De minister van Justitie, Dan Sample" and the page lists "Gouvernement/Regering"
- **THEN** both name no member and the government, and the methods agree

#### Scenario: Missing signatures
- **WHEN** the page lists two members, the signatures name one, and one amendment of the sheet has no signature line read
- **THEN** the sheet is not compared, and the row says why
