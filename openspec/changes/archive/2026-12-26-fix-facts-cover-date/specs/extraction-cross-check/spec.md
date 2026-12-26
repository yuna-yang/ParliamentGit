## ADDED Requirements

### Requirement: The date a document prints is compared with the dossier page as a fact of its own
The check of a document's number and date SHALL compare the number the dossier page gives with the number printed in the header of the document's first page and in the file's properties, and SHALL compare the date printed on the first page, once in Dutch and once in French, with the dates the dossier page prints for the document as a different fact: the cover prints the document's own date, the dossier page its filing date and its distribution date. The cover date SHALL match when it lies from 21 days before the filing date up to the later of the filing date and the distribution date (the filing date when no distribution date is printed); the row then agrees and its detail SHALL name which date the cover matches (the filing date, the distribution date, between the two, or how many days before filing). A cover marked "TER VERVANGING VAN HET VROEGER RONDGEDEELDE STUK" or "EN REMPLACEMENT DU DOCUMENT DISTRIBUÉ PRÉCÉDEMMENT" SHALL be compared with the latest date the page prints for the document, and the row SHALL say that it is a replacement. A cover date outside the window SHALL be "the sources differ" only when the Dutch and the French cover print the same date and a plain text search of the stored dossier page, written without the page's parser, finds the page's dates in the document's own part of the page; `detail.printed` SHALL then hold the dossier page's dates and the cover's date, each with its place and its two readings, and nothing SHALL be corrected. Otherwise the row SHALL disagree, as SHALL any difference in the number.

#### Scenario: A cover dated on the day of distribution
- **WHEN** the page prints filing 2024-10-09 and distribution 2024-10-10 and the cover prints 10 oktober 2024 and 10 octobre 2024
- **THEN** the row agrees and its detail says that the cover prints the distribution date

#### Scenario: A cover dated before filing
- **WHEN** the cover prints a date 18 days before the filing date
- **THEN** the row agrees and its detail says 18 days before the filing date; at 22 days before, outside the window, the sources differ

#### Scenario: A year mistyped on the dossier page
- **WHEN** the page prints filing 2028-12-18 and distribution 2025-12-19, the cover 18 december 2025 in both languages, and the text search of the stored page finds both dates in the document's part
- **THEN** the row is "the sources differ" with the page's dates and the cover's date, and nothing is corrected

#### Scenario: The second reading of the page does not confirm it
- **WHEN** the cover date lies outside the window and the text search does not find the stored filing date in the document's part of the page
- **THEN** the row disagrees

#### Scenario: The two languages of the cover differ
- **WHEN** the cover date lies outside the window and the Dutch and French dates are not the same, or only one is read
- **THEN** the row disagrees, not "the sources differ"
