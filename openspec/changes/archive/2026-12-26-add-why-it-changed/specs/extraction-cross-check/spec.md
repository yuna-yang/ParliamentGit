## ADDED Requirements

### Requirement: The parts of a government bill's main document are answered by its bookmarks
The cross-check SHALL compare, for every main document of a government bill read for its parts, the pages on which the headings reader puts the preliminary draft, the opinion of the Council of State and the bill with the pages the PDF's bookmarks name for them (AVP, RVS, PRJ), as a check of its own ("document-parts"). They agree when both give the same pages for each of the three parts; there is no tolerance. A PDF without bookmarks, or whose bookmarks name none of the three, SHALL be not comparable with the reason. The check SHALL say that it tells nothing about the commentary on the articles or about committee reports.

#### Scenario: Agreement
- **WHEN** the headings and the bookmarks put the draft on page 5, the opinion on page 6 and the bill on page 7
- **THEN** the row says the methods agree

#### Scenario: A bookmark on another page
- **WHEN** the bookmark of the opinion stands on page 5 and its heading on page 6
- **THEN** the row is a disagreement that names the opinion
