## ADDED Requirements

### Requirement: A changed paragraph names what is printed under its article number
Under every reworded or removed paragraph whose article, in the earlier version, has at least one passage stored in the numbering of that version, the comparison SHALL show a collapsed line that starts "Printed under this article number:" and names each passage by its source (the commentary, the Council of State, the committee report), its document number and its page, each opening the passage and the page of the official PDF. A passage of the opinion SHALL be named as numbered as the preliminary draft. The page SHALL say that the passages were found by software from the printed headings and checked by no editor, that a passage may be about another paragraph of the article, and that the site does not say that it led to the change. A paragraph the later version adds, and a paragraph under no article, SHALL get no line. A release-pinned comparison SHALL show no line.

#### Scenario: Three sources
- **WHEN** the commentary, the opinion and a report print a passage under "Art. 2" in the numbering of the earlier version and the paragraph of article 2 is reworded
- **THEN** one line names the three, the opinion as numbered as the preliminary draft

#### Scenario: No affirmative cause
- **WHEN** the comparison is shown with such lines
- **THEN** no text on it says that a passage is the reason or the cause of a change
