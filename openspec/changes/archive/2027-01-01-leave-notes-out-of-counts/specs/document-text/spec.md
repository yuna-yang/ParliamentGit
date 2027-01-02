## MODIFIED Requirements

### Requirement: The role of a footnote changes nothing else
The text, the place, the anchor and the language of a footnote SHALL be those it would have as body. Where a version starts and ends,
the amendments, the search, the citations and the checks SHALL take a footnote as they take body text; the
checks SHALL keep a list of these roles of their own. The comparison and the counts of changes leave footnotes out.

#### Scenario: A version that ends with a note
- **WHEN** the last block of a stored version is a footnote
- **THEN** the version is found and read up to that note

#### Scenario: A note on an amendment sheet
- **WHEN** a note stands under the text of an amendment
- **THEN** the amendment is read as before, and the note is its footnote

#### Scenario: A reader looks for the words of a note
- **WHEN** a word that stands only in a note is searched
- **THEN** the note is found, and its link opens the document at the note
