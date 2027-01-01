## ADDED Requirements

### Requirement: The counts of changed paragraphs are made again from the stored lines
The check of the counts SHALL count unchanged, reworded, moved, removed and added paragraphs a second time by the definitions of the comparison and without any of its functions or patterns: the cutting of the stored lines into paragraphs, the reading of headings and their notes, the similarity of two paragraphs and their pairing. Both ways SHALL start from the same two versions, and the page SHALL say so.

#### Scenario: A heading only one way joins to its text
- **WHEN** the comparison leaves "Art. 17 (anciens art. 16 et 17)" a paragraph of its own and the second count joins it to the text under it
- **THEN** the row is a disagreement and says that the two ways cut the text differently

#### Scenario: A list printed elsewhere
- **WHEN** the later version prints one of three identical paragraphs before the two others
- **THEN** both ways count two unchanged and one moved

### Requirement: The counts of changed paragraphs have no tolerance
The verdict of the check of the counts SHALL be agreement only when both ways cut both versions into the same paragraphs and all five counts are the same, and disagreement otherwise. The row SHALL name each count that differs and by how much.

#### Scenario: Text lost in both versions
- **WHEN** one way loses the same paragraph of both versions, so that all counts stay the same
- **THEN** the verdict is disagreement and the summary says how many paragraphs are cut otherwise

#### Scenario: One paragraph more is unchanged
- **WHEN** the second count finds one unchanged paragraph more and one reworded paragraph less
- **THEN** the verdict is disagreement and the summary reads "+1 unchanged, -1 reworded"
