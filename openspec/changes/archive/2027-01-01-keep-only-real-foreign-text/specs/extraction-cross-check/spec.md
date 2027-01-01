## MODIFIED Requirements

### Requirement: The language of a column is tested against its words
The body blocks of one language on one half of a page SHALL count as one contradiction when together they hold at least
four common words of the other language and ten times as many as of their own. A paragraph printed on both halves of the page
and stored in a language of each SHALL NOT count in a column that also holds a common word of its own outside it: it is a quotation.

#### Scenario: A quotation
- **WHEN** a Dutch column quotes a French sentence
- **THEN** nothing is counted

#### Scenario: A quotation printed in both columns
- **WHEN** a Dutch judgment stands in the Dutch and in the French column of a page, its lines broken otherwise
- **THEN** nothing is counted

#### Scenario: One sentence over a quotation
- **WHEN** a French column holds "Le délégué déclare ce qui suit:" over an answer printed in Dutch in both columns
- **THEN** nothing is counted
