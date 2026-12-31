## ADDED Requirements

### Requirement: Shared wording stops at what is printed around a text
For version-bounds, the run of wording a document shares with another document of its dossier SHALL NOT cross a block that the Chamber prints around a text: the address of a resolution, a heading that holds only the type of the document, the list of the dossier's documents ("Zie:"), a dating line with its place, the King's name, or the signatures.

#### Scenario: The same annex in both documents
- **WHEN** a bill and the adopted text print the same tables, in the bill behind the dating line and the signatures
- **THEN** the shared wording ends at the last paragraph before the dating line

#### Scenario: The address of a resolution
- **WHEN** both documents print "De Kamer van volksvertegenwoordigers," above the first recital
- **THEN** the shared wording starts at the first recital

### Requirement: A date or a name alone is no edge of a text
A date alone in its block SHALL count as printed around a text only beside another date or above a signature, and one name with a party only below a date.

#### Scenario: A date in a table
- **WHEN** a paragraph of the text holds only "2 september 2024" and no date or name stands beside it
- **THEN** the run goes on past it

### Requirement: What the comparison of words leaves out
For the shared wording of version-bounds, the words SHALL be compared without the hyphens between letters. The cover SHALL be left out, and the second page only when it holds the list of abbreviations. One shared paragraph SHALL be no answer.

#### Scenario: A word cut at a line end
- **WHEN** one document prints "parlemen-taire" and the other "parlementaire"
- **THEN** the two are the same word

#### Scenario: A short text on the second page
- **WHEN** an adopted text begins on its second page, which holds no list of abbreviations
- **THEN** the shared wording is read from that page on

### Requirement: Of several parts with the articles, the bill is the one held best
When more than one part between such blocks holds the heading of an article 1 and text in both languages, the shared wording SHALL be read in the part of whose words the other document holds the largest share, what stands before that heading (the King's preamble) left out. A part that the other document prints behind an earlier one SHALL NOT be taken for the bill, unless the earlier one is held less than half as well.

#### Scenario: Draft and bill in one file
- **WHEN** a file prints the preliminary draft with the opinion on it, and then the bill
- **THEN** the shared wording is read in the bill

#### Scenario: A treaty behind the bill
- **WHEN** both documents print, behind the articles of the bill, a treaty with articles of its own, and only the bill was amended
- **THEN** the shared wording is read in the bill

#### Scenario: A memorandum that quotes article 1
- **WHEN** the memorandum prints article 1 word for word and comments on the others, and the bill follows
- **THEN** the shared wording is read in the bill
