## MODIFIED Requirements

### Requirement: No guessed language
A block whose language cannot be determined from its words, from its column, or from the pages beside it SHALL be labelled as
not determined.

#### Scenario: A signature line
- **WHEN** a centred line holds only a person's name
- **THEN** its language is recorded as not determined

## ADDED Requirements

### Requirement: The language of a column from the pages beside it
A column of a two-column page whose text does not tell its language SHALL take the one that the nearest pages before and
after, at most three away, with two columns told by their own text, give it, if they agree and the other column is told and
agrees. Where only one page speaks, the column SHALL hold words of that language.

#### Scenario: A French column that quotes Dutch
- **WHEN** half of a French column quotes Dutch articles, and the pages beside it have Dutch on the left and French on the right
- **THEN** every block of the column is French, its article headings too

#### Scenario: One language in both columns
- **WHEN** a coordinated text has Dutch in both columns, page after page
- **THEN** both columns stay Dutch

### Requirement: A page neither of whose columns tells its language
Where neither column is told, the nearest told pages on both sides SHALL speak and agree, and more of the page's words SHALL
fit them than speak against them, 80 % of them with quotations left out, or none tell and both columns of those pages hold
one language.

#### Scenario: Article numbers alone in a coordinated text
- **WHEN** a page of such a text holds only an article number in each column
- **THEN** both take the language of the pages beside it

#### Scenario: A page whose columns stand the other way round
- **WHEN** the abbreviations on page 2 have French on the left, and the pages after it Dutch
- **THEN** the page's blocks keep their own reading

### Requirement: Pages with one language in both columns
Pages with one language in both columns SHALL say nothing of a column beside them that holds words of another.

#### Scenario: A quotation that fills both columns of the pages beside it
- **WHEN** the pages before and after hold one French quotation in both columns, and the page between has a Dutch column
- **THEN** that column stays Dutch

### Requirement: Text in the other language follows its column only as a quotation
Text that tells another language than its column is given SHALL take the column's only where half or more of it also stands
in the other column, on that page or the next to it. Other such text SHALL keep its own reading, and text that tells no
language beside it in its band of the page SHALL stay as it is.

#### Scenario: A table in one language across both columns
- **WHEN** a Dutch table stands across both halves of a page with two languages
- **THEN** its right half stays Dutch, and its figures without words stay undetermined

### Requirement: Ordinals are no words
Letters that follow a figure without a space, as in "1er", SHALL NOT count as a word of any language.

#### Scenario: A French table of article numbers
- **WHEN** a column holds "1649bis, § 1er" and other such references only
- **THEN** it is not told Dutch by "er"

### Requirement: A column filled by a quotation
A column told in one language SHALL take the other where it holds at least 40 letters of confidently read text in that
language, the other column agrees, and the nearest told pages on both sides give it that language.

#### Scenario: A long quotation in both columns
- **WHEN** both columns quote a Dutch judgment at length and the right one goes on in French, between pages with French on the right
- **THEN** the right column is French

#### Scenario: Nothing but the quotation
- **WHEN** both columns of a page hold only the Dutch quotation
- **THEN** both stay Dutch
