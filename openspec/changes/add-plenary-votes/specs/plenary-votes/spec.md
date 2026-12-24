# Spec Delta

## Purpose
Record who voted what in a plenary roll call, tied to the exact report text, without deriving support or influence from sponsorship.

## ADDED Requirements

### Requirement: Roll-call extraction
The system SHALL extract from a Chamber plenary report every roll call with its vote number (kept as a string), the subject text as printed, and the lists of members under yes, no and abstain, each with the printed count.

#### Scenario: Rejected amendment
- **WHEN** the report of 2 May 2024 contains vote 071 with 0 yes, 99 no and 27 abstentions
- **THEN** a roll call 071 is stored with those counts and 126 ballots

### Requirement: Checked totals
The system SHALL compare each printed count with the number of listed names and the printed total, and SHALL flag every difference for review instead of correcting it. A recorded zero SHALL be stored as zero; an absent count SHALL be stored as unknown.

#### Scenario: Count mismatch
- **WHEN** a roll call prints 99 no but lists 98 names
- **THEN** it is flagged and not shown as verified

### Requirement: Member identity at the sitting date
The system SHALL link a ballot to a member only when the name resolves uniquely in the membership at the sitting date; otherwise the ballot SHALL remain with its printed name and an unresolved marker. Names SHALL never be merged by surname alone.

#### Scenario: Duplicate surname
- **WHEN** two members share a surname and the report prints only the surname
- **THEN** the ballot stays unresolved and appears in the review queue

### Requirement: Distinct facts
The system SHALL show a document's listed authors, a roll call on an amendment and a roll call on the whole proposal as three separate facts, and SHALL NOT label a member as supporting or opposing a provision from sponsorship. A withdrawn amendment SHALL appear as an event with no ballot.

#### Scenario: Sponsor votes against
- **WHEN** an amendment's listed author appears under "no" on that amendment and under "abstain" on the whole proposal
- **THEN** the page shows both ballots separately with source anchors and no summary stance
