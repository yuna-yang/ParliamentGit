## MODIFIED Requirements

### Requirement: What an amendment is about
The provision an amendment targets SHALL be stored as the sheet prints it on lines of its own under the heading, also when it runs over several lines. When the sheet prints no target, the amendment SHALL be read only when the paragraph under the heading says what to do and names the provision, or is the order of a list of changes that name theirs; no target SHALL then be stored. Any other line there SHALL make the amendment not read, with that line in the reason.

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
