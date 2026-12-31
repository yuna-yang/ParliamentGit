## ADDED Requirements

### Requirement: The end of a text is compared in each language
Where closing lines are read, the run of articles SHALL say at which paragraph the text ends in each language, and the check SHALL compare it with the last paragraph the site gives in that language. A difference in one language SHALL be a disagreement. The row SHALL name the paragraphs inside the stored range that are no text of the bill.

#### Scenario: One language ends elsewhere
- **WHEN** both methods give the same range and the Dutch text of the site ends with the dating line
- **THEN** the methods disagree and the row names both Dutch paragraphs

### Requirement: Agreement on one mark is named
Where the methods agree and every one of them takes the last paragraph from the end of the document, or from the heading of the annex, the row SHALL say that no second method confirms the last paragraph. The command and the page SHALL count such rows beside the rows that agree. Two methods that stop before an annex by one rule SHALL be named as one for the last paragraph.

#### Scenario: No closing line
- **WHEN** an adopted text prints no closing line and no annex, and no other document shares its last words
- **THEN** the row agrees, says that no second method confirms the last paragraph, and is counted apart

### Requirement: Another document confirms an end only where it ends
Words that another document holds SHALL confirm the last paragraph only with a closing line behind it, or when that document ends with the same paragraph.

#### Scenario: Another version goes on
- **WHEN** another document prints the same paragraph and more articles behind it
- **THEN** it does not confirm the last paragraph

#### Scenario: Another version ends there too
- **WHEN** another document ends with the same paragraph
- **THEN** the row names that document and is not counted apart

### Requirement: A jump in the printed numbering is a reason
When the article numbers a document prints skip one or more and go on, and the shared wording leaves an edge open, the row SHALL be not comparable with the reason class `numbering-jump` and name both numbers.

#### Scenario: Article 7, then article 10
- **WHEN** a bill prints articles 1 to 7 and then 10 to 22
- **THEN** the reason names articles 7 and 10

#### Scenario: An article read in the wrong language
- **WHEN** the missing number is printed in a block of the other language
- **THEN** the document is not said to skip it

### Requirement: A date inside the text and a misprinted year
The date of one language that stands before the last paragraph of the other SHALL be no edge for the shared wording. A line that holds only a place and a date, or only a date beside another one, SHALL be read as a dating line also when its year has a digit too few or too many.

#### Scenario: A year with three digits
- **WHEN** a bill is closed by "Gegeven te Brussel, 22 juni 206."
- **THEN** that line is the edge of the text
