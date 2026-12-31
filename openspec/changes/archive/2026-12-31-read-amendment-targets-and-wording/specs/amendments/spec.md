## ADDED Requirements

### Requirement: What an amendment is about
The provision an amendment targets SHALL be stored as the sheet prints it on lines of its own under the heading, also when it runs over several lines. When the sheet prints no target, the amendment SHALL be read only when the paragraph under the heading says what to do and names the provision; no target SHALL then be stored. Any other line there SHALL make the amendment not read, with that line in the reason.

#### Scenario: Target in the plural
- **WHEN** the line under the heading is "Verzoeken 5 tot en met 8"
- **THEN** it is stored as the target

#### Scenario: Instruction that opens like a target
- **WHEN** the paragraph under the heading is "Verzoek 1 vervangen door:"
- **THEN** it is stored as the instruction, and the amendment has no target

#### Scenario: Instruction that names no article
- **WHEN** the paragraph under the heading is "Het eerste lid vervangen door “een”."
- **THEN** the amendment is not read

#### Scenario: Under a heading that names the amendment it amends
- **WHEN** that heading is followed by "De woorden “een” vervangen door “twee”."
- **THEN** the amendment is read without a target: the provision is the amendment it amends

### Requirement: The later parts of an amendment
The head of a later part that continues the letter or number of the part before it SHALL be stored as a target too, and SHALL end wording whose quotation mark was never closed, with a note. Inside such wording only an article by its number counts, and only when an instruction follows; otherwise the amendment SHALL not be read. Outside wording, an article alone on a line SHALL be a target as well.

#### Scenario: Second part behind a mark that never closes
- **WHEN** the wording of part "A: Art. 3" lacks its closing mark and the line "B: Art. 5" follows
- **THEN** that line is a target and the paragraph after it an instruction

#### Scenario: A lettered list inside the wording
- **WHEN** wording that is still open goes on with "B. Hoofdstuk twee"
- **THEN** that line stays proposed wording

### Requirement: The page shows an amendment in printed order
The amendments page SHALL show targets, instructions and proposed wording in the order the sheet prints them.

#### Scenario: An amendment in two parts
- **WHEN** an amendment prints "A: Art. 3" with its instruction and "B: Art. 5" with its own
- **THEN** the page shows each instruction under its own article

### Requirement: Proposed wording is told from the instruction by both columns
Proposed wording SHALL be told from the instruction by the quotation marks of the sheet. When the marks of a column do not pair, or run on over the next instruction, that column SHALL be divided as the other only when each paragraph stands beside one of the other column, the other column's division has no fault by its own marks and announcements, and the misprinted column can take it. The text SHALL stay as printed.

#### Scenario: A mark turned round
- **WHEN** the Dutch wording opens with ” and the French one beside it with “
- **THEN** both paragraphs are stored as proposed wording, as printed

### Requirement: Where no column is certain
When neither column can lend its division, the division SHALL follow from the announcements, the items of the lists and the closing marks, and SHALL be used only when both columns give the same. When they do not, the amendment SHALL not be read, with the reason.

#### Scenario: Both columns lack the closing mark behind item a)
- **WHEN** both columns announce item "b)" behind wording that ends on the closing mark of a quoted word
- **THEN** item "b)" is an instruction, as item "a)" is

#### Scenario: The other column is not certain
- **WHEN** the Dutch mark is turned round and the French wording is never closed
- **THEN** the amendment is not read, and the reason names the place of the mark

#### Scenario: Announced wording is missing
- **WHEN** an instruction ends on "vervangen als volgt:" and no proposed wording is found after it
- **THEN** the amendment is not read, with the place of that instruction in the reason

#### Scenario: Changes in quotation marks
- **WHEN** an instruction ends on "de volgende wijzigingen aanbrengen:" and the changes stand in quotation marks
- **THEN** the amendment is not read

### Requirement: A settled misprint is told on the amendment
An amendment whose division was settled in this way SHALL carry a note that names the column, what is misprinted, the place of the paragraph concerned, and what the division was taken from. The amendments page, the JSON and the amendments dataset SHALL give it with the amendment. It SHALL not make the sheet count as read in part.

#### Scenario: Division taken from the French column
- **WHEN** the Dutch mark of amendment 1 is turned round and the French column settles it
- **THEN** the amendment shows a note that names the Dutch column, the place of the mark and the French column, and the sheet is read in full

### Requirement: Notes at the foot of the page
A paragraph that opens with a number SHALL be stored as a footnote when the other column prints a paragraph with the same number beside it and that number is set against a word or mark, and not against a unit ("m2"), in the text before it, and no other text of the amendment follows on that page.

#### Scenario: Note under the wording
- **WHEN** the wording ends on "van de EU1;”" and both columns then print a paragraph "1 ..."
- **THEN** that paragraph is a footnote, and neither instruction nor wording
