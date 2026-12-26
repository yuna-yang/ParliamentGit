## ADDED Requirements

### Requirement: The detail shows what is printed under the article number
The detail of a change SHALL show, under the heading "Printed under this article number", each passage the comparison names for its paragraph, with its source, document, page, the start of its printed text, a link to the whole passage and to its page of the official PDF, and the label that it was found by software and checked by no editor. For a passage of the opinion it SHALL say that the article is that of the preliminary draft and need not be that of the bill. When no passage is shown it SHALL say why (a paragraph the later version adds, a paragraph under no article, or none read in that numbering) and link to the Discussion page. A vote in committee SHALL be described as kept only as the sentence the report prints, joined to no amendment.

#### Scenario: Opinion on the same number
- **WHEN** the opinion prints a passage under "Article 2" and the draft and the bill print the same number of articles
- **THEN** the detail shows it and says that article 2 of the preliminary draft need not be article 2 of the bill
