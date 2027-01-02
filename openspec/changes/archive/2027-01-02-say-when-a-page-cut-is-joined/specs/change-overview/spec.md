## MODIFIED Requirements

### Requirement: Limits are printed beside the counts
Wherever the counts of a dossier are shown, the page SHALL state what counts as moved, that a printed note of a former number names the partner of a paragraph, that differences only in spaces or capitals are not counted, that a word broken at the end of a printed line is not counted as a change, that a paragraph cut by a page break is one where the software can tell that it goes on and two otherwise, that recognised notes at the foot of a page are left out and that a block is divided at a line holding only the number of an article, chapter, title, section or book, and that several paragraphs, a list or a quoted text one printing stores as one block and the other as several is still counted as reworded, removed or added, and, for versions found by software, that a version may start or end in the wrong place, that a note at the foot of a page that was not recognised is counted as text, that annexes are meant to be left out, and that no editor checked the versions. The overview of a legislature SHALL give the share of such paragraphs as measured, naming the set of comparisons and the date of the measurement.

#### Scenario: Dossier with versions found by software
- **WHEN** a reader opens the overview of such a dossier
- **THEN** these limits and the notice that no editor checked the versions stand beside the counts
