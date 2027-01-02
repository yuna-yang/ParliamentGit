## ADDED Requirements
### Requirement: A text that is not stored is not called a text without a version
Where a comparison starts from a later document, the dossier page SHALL say whether the text of the main document is stored and holds no version, or is not stored. The coverage SHALL count the comparisons whose main document has no stored text, the documents listed, those without a stored text, and those of them larger than the site reads.

#### Scenario: The main document is too large
- **WHEN** a dossier is compared from a later document and no text of its main document is stored
- **THEN** its page says that the text of the main document is not stored here, not that no version was located in it
