## ADDED Requirements

### Requirement: pdf-text confirms a second copy with the second reader
Where the stored text leaves out a second copy, the pdf-text check SHALL read the file with PDFium, compare PDFium's words of the second half with those of the first page against page in their order, by code of its own, leave the not-text areas of the first copy out of both, and compare the stored text with the first copy only. When PDFium's page count is not twice the pages stored, or less than 0.95 of the words match, or a page matches less than half, the row SHALL be a disagreement that says so.

#### Scenario: Confirmed
- **WHEN** the stored text holds the first 3 of 6 pages and PDFium reads pages 4 to 6 as pages 1 to 3
- **THEN** only pages 1 to 3 are compared and the summary names the second copy

#### Scenario: Not confirmed
- **WHEN** the record names a second copy and PDFium reads other text on those pages
- **THEN** the row is a disagreement

### Requirement: The readings of the file see the first copy only
The bookmarks read for version-bounds and document-parts, and the heading count of an amendment sheet, SHALL leave out the second copy of a file whose stored text names one.

#### Scenario: Bookmarks of both copies
- **WHEN** both copies bookmark their bill
- **THEN** only the bill of the first copy is named, and it ends where the first copy ends at the latest
