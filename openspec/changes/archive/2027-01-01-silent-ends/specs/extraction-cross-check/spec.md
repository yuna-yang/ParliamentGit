## ADDED Requirements

### Requirement: A report is checked by its recitals and requests
For a report that prints the text discussed, the check SHALL read the first recitals A, B, C and the requests 1, 2, 3 behind them, in Dutch and in French, by patterns of its own, and end with the last request and its list. A full stop closes a list of requests. Without a numbered section close behind, or when the requests go on behind that section, this method SHALL give no answer.

#### Scenario: The version runs on
- **WHEN** a stored version of a report goes on behind the last request into the discussion
- **THEN** the methods disagree

### Requirement: Another document confirms an end by its own version
Where no closing line is printed, another document SHALL confirm the last paragraph only when its stored version ends with the same paragraph and something else closes it: a closing line, or a heading where this one ends with the document, or the reverse. Otherwise the row SHALL say that no second method confirms the last paragraph, and be counted apart.

#### Scenario: Two documents that only stop there
- **WHEN** two adopted texts end with the same paragraph and neither prints a closing line or an annex
- **THEN** both rows are marked as not confirmed

#### Scenario: The other version ends earlier
- **WHEN** an annex is taken for text here, and the other document holds the same words behind the end of its version
- **THEN** it confirms nothing

### Requirement: Tables behind a text need two marks
The check SHALL take what follows the last article's page for tables only when the share of figures is high and, besides, either the heading of a table stands at the top, or no heading of an article follows.

#### Scenario: Articles with many amounts
- **WHEN** a third of the words behind the page are figures and "Art. 40" stands among them, without the heading of a table
- **THEN** the text goes on

### Requirement: A second proposal behind signatures is no text of the first
Behind articles that stand under their own type heading and that members dated and signed, the heading of an annex or of another text that opens a page SHALL end the choice of the article run.

#### Scenario: A signed explanatory text
- **WHEN** an explanatory text that quotes an act with its date stands before the proposal
- **THEN** the articles of the proposal are the text

### Requirement: A title is no division
"Eerste", "premier" and like words in front of another word SHALL number a division only when that word names one.

#### Scenario: The title of a budget
- **WHEN** "Eerste aanpassing van de Middelenbegroting" stands above article 1
- **THEN** the text starts below it
