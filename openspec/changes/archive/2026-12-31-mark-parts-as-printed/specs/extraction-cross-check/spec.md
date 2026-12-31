## MODIFIED Requirements

### Requirement: The parts of a government bill's main document are answered by its bookmarks
The cross-check SHALL compare, for every main document of a government bill read for its parts, the pages on which the headings reader puts the preliminary draft, the opinion of the Council of State and the bill with the pages the PDF's bookmarks name for them (AVP, RVS, PRJ), as a check of its own ("document-parts"). They agree when both give the same pages for each of the three parts; there is no tolerance. A heading that numbers the next part of its kind (a number one higher than that of the heading of that kind before it, which counts as 1 without a number) and stands behind a bookmark of that kind, before the bookmark that opens any other file, SHALL be no difference, because a bookmark opens a file and a file can print two parts; the row SHALL name its page. A PDF without bookmarks, or whose bookmarks name none of the three, SHALL be not comparable with the reason. The check SHALL say that it tells nothing about the commentary on the articles or about committee reports.

#### Scenario: Agreement
- **WHEN** the headings and the bookmarks put the draft on page 5, the opinion on page 6 and the bill on page 7
- **THEN** the row says the methods agree

#### Scenario: A bookmark on another page
- **WHEN** the bookmark of the opinion stands on page 5 and its heading on page 6
- **THEN** the row is a disagreement that names the opinion

#### Scenario: Two drafts in one file
- **WHEN** the bookmark of the draft stands on page 23, that of the opinion on page 74, and headings print "VOORONTWERP VAN WET (1)" on page 23 and "(2)" on page 35 (56K1379001)
- **THEN** the row says the methods agree and names the further draft on page 35

#### Scenario: A numbered heading in another file
- **WHEN** the file of the impact analysis starts on page 60 and a heading "VOORONTWERP VAN WET (2)" stands on page 65
- **THEN** the row is a disagreement

#### Scenario: A number printed twice
- **WHEN** headings print "(1)", "(2)" and again "(2)" in one file
- **THEN** the first "(2)" is named as a further part and the second is a disagreement

#### Scenario: A second heading without a number
- **WHEN** a second heading of the bill without a number stands on a page no bookmark names
- **THEN** the row is a disagreement
