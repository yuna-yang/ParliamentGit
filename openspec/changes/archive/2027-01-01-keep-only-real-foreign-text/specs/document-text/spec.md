## MODIFIED Requirements

### Requirement: Text in the other language follows its column only as a quotation
Text that tells another language than its column is given SHALL take the column's only where half or more of it also stands
in the other column, on that page or the next to it, or where a name or words in quotation marks alone tell that
language: its lower-case words outside them that only one of the two languages has are not more of the other. Other such text SHALL keep its own reading, and text that tells no
language beside it in its band of the page SHALL stay as it is.

#### Scenario: A table in one language across both columns
- **WHEN** a Dutch table stands across both halves of a page with two languages
- **THEN** its right half stays Dutch, and its figures without words stay undetermined

#### Scenario: A name or words in quotation marks
- **WHEN** a French column holds "N° 6 de M. Van Quickenborne", or a Dutch one an instruction that quotes a French sentence
- **THEN** the heading is French and the instruction Dutch
