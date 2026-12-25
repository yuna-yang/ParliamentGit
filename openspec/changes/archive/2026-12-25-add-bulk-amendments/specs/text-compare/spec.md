## ADDED Requirements

### Requirement: A changed paragraph names the amendments that propose its wording
In the comparison of a working copy, under each changed or added paragraph for which an amendment read for the dossier matches by the rule of the change detail, the page SHALL show one collapsed line per amendment, "Amendment no. N in document M proposed wording that matches this change", which opens to: that the match was made by software on wording, with the matcher's version; that it does not show the amendment was adopted or is why the text changed; whether software read the amendment; and links to the amendment as printed and to the block of its proposed text. The page SHALL say how many paragraphs have such a line and that a stock phrase can match several amendments. The lines SHALL NOT be shown in the comparison of a release. A dossier without read amendments SHALL show none, and the page SHALL say whether amendments were read for the dossier.

#### Scenario: Wording proposed by amendment 1
- **WHEN** the later version's second article is the wording amendment 1 of document 002 proposes
- **THEN** the line "Amendment no. 1 in document 002 proposed wording that matches this change" stands collapsed under that paragraph

#### Scenario: Amendment not read
- **WHEN** the only amendment with that wording is stored as not read
- **THEN** no line is shown

#### Scenario: Large dossier
- **WHEN** a dossier has 92 read amendments and 436 changed or added paragraphs
- **THEN** the lines are computed with the request, from wording prepared once for the page
