## ADDED Requirements

### Requirement: A file that holds its document twice is stored once
The system SHALL take a PDF as holding its document twice when it has an even number of pages, the words of its second half match those of its first half page against page at 0.95 or more of the words of the longer half, every page of the second half shares at least half of its words with the page at its place in the first, and each half holds at least 100 words. It SHALL then store only the pages of the first copy, store their number as the pages of the text, record the page the second copy starts on, and show on the document's page the note "the file holds the document twice from page N; the second copy is not stored". Bookmarks of the file SHALL NOT decide this.

#### Scenario: A doubled file
- **WHEN** a file of 6 pages prints its pages 1 to 3 again as pages 4 to 6, with a line broken otherwise in one of them
- **THEN** the stored text holds pages 1 to 3 only, its record names page 4, and the document page shows the note

#### Scenario: A repeated bookmark over other text
- **WHEN** a file has a later top-level bookmark that names the document again and the text from there is other text
- **THEN** every page is stored and no note is made

#### Scenario: A second half that differs on a page
- **WHEN** the second half matches the first but one of its pages shares less than half of its words with its counterpart
- **THEN** every page is stored

#### Scenario: Repeated text inside a document
- **WHEN** an annex prints the articles of the bill again, or two language columns stand side by side
- **THEN** every page is stored
