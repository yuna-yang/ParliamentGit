# topic-pages Specification

## Purpose
List the dossiers under the Eurovoc main descriptor the Chamber prints on their page, exactly as printed, and say how many dossiers print none.

## Requirements

### Requirement: List of main descriptors
The site SHALL list, at `/topics/`, every Eurovoc main descriptor printed on a stored dossier page, exactly as printed, with the number of dossiers that print it, and SHALL state how many of the stored dossiers print a main descriptor and that the others appear under no topic. Descriptors SHALL NOT be translated, merged, split or assigned by software.

#### Scenario: Coverage
- **WHEN** 2 of 5 stored dossiers print a main descriptor
- **THEN** the page lists the descriptors of those 2 with their counts and says that 2 of 5 dossiers print one

### Requirement: Page per descriptor
The site SHALL show, for one main descriptor, the dossiers that print it, newest first, each with the type printed for its main document, the status printed on the dossier page, the last line of its procedure calendar with its date, and whether a comparison of versions exists. A descriptor that no stored dossier prints SHALL be answered as not found.

#### Scenario: Dossiers of a descriptor
- **WHEN** a reader opens the page of a descriptor printed on two dossiers
- **THEN** both are listed with type, status, last calendar line and a mark when their text is compared

#### Scenario: Unknown descriptor
- **WHEN** the address names a descriptor no dossier prints
- **THEN** the answer is "not found"
