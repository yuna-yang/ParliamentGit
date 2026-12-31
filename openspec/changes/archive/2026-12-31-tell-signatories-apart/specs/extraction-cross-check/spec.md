## ADDED Requirements

### Requirement: Names the sheet and the dossier page print differently
When the signature lines and the author lines of a sheet name different persons, the row SHALL be "the sources differ" only when a second search confirms every difference: of all stored blocks of the sheet, whatever part of an amendment they were read as, and of the stored dossier page, without the amendment reader and without the parser of the page. `detail.printed` SHALL hold what each prints, with its place and its two readings. Otherwise the row SHALL disagree or stay not compared.

#### Scenario: An author who signs nothing
- **WHEN** the page lists Dan Mocker, no signature line names him, and his name stands on no line of its own in the sheet
- **THEN** the sources differ

#### Scenario: A signature the reader missed
- **WHEN** the page lists Dan Mocker and "Dan Mocker (B)" stands in a block that no signature was read from
- **THEN** the row is a disagreement

### Requirement: Nobody is said not to sign on a doubtful line
The row SHALL NOT say that a listed author signs no amendment when the sheet prints, on a line of its own, that name with a few letters changed, with the family name first, with an initial or behind a title, or when a signature line taken for no name holds a word of it. A sheet where the names under an amendment could not be read SHALL NOT agree while a person whom neither side names stands in it as a signature does. A name that both sources print alike SHALL be no difference between them.

#### Scenario: The family name first
- **WHEN** the page lists Dan Mocker, no signature was read for him, and the sheet prints "Mocker Dan (B)" on a line of its own
- **THEN** the row is a disagreement, not "the sources differ"

#### Scenario: A name under an amendment that was not read
- **WHEN** both sides name Bea Sample, one amendment was not read, and "Dan Mocker (B)" stands on a line of the sheet
- **THEN** the sheet is not compared, and the row names Dan Mocker

### Requirement: A printed name nobody in the register has
A name that no person of the register has SHALL be joined to nobody. The row SHALL show it as printed, beside the one person whose name comes nearest: at most three letters apart and at most one letter in five, or one the beginning of the other. When no name comes near, or two come equally near, the sources SHALL differ only when each side then has exactly one name too many.

#### Scenario: A misspelt signature
- **WHEN** a sheet is signed "Bea Sampel" and the page lists "Bea, Sample"
- **THEN** the sources differ, and no signature is joined to Bea Sample

#### Scenario: A misprinted author
- **WHEN** the page lists "Alfred, Mocker", nobody has that name, and the sheet signs one person the page does not list
- **THEN** the sources differ, and both names are shown

### Requirement: Both printed headings of a misprinted one
When a sheet prints the heading of an amendment in one language in both columns, the row of the amendment numbers SHALL hold both headings as printed in its detail and name them in its summary.

#### Scenario: A French heading over the Dutch column
- **WHEN** both columns print "N° 99 de M. Tester"
- **THEN** the summary and the detail hold both lines, with the number and the page

## MODIFIED Requirements

### Requirement: Who put a sheet forward is answered a second way
`cross_check` SHALL compare, for every amendment sheet whose amendments are stored, the persons the sheet's signature lines were joined to by `match_names` with the authors the dossier page lists for that sheet as a document: by the member key on the line, and only for a line without a key by the same rules of the person lookup; the line of the government SHALL count as the government. The methods SHALL agree when both name the same persons and both or neither name the government, with no tolerance. A side SHALL give no answer when one of its names could not be joined to exactly one person or when it has no line; the sheet SHALL NOT be compared when the dossier page lists persons no signature line names while the names under an amendment of the sheet could not be read; an amendment that was read and prints no name SHALL leave no hole. A signature line without a stored outcome SHALL keep its side from answering. The check SHALL say what the methods share (the roster, and the rules for a page line without a key) and SHALL be shown as agreement of program methods, never as verified.

#### Scenario: Agreement
- **WHEN** the signature lines name Cor Van Tester and Dan Sample and the dossier page lists the same two
- **THEN** the row says that both name the same 2 persons

#### Scenario: Government
- **WHEN** a sheet is signed "De minister van Justitie, Dan Sample" and the page lists "Gouvernement/Regering"
- **THEN** both name no member and the government, and the methods agree

#### Scenario: Missing signatures
- **WHEN** the page lists two members, the signatures name one, and one amendment of the sheet could not be read
- **THEN** the sheet is not compared, and the row says why
