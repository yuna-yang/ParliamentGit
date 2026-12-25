## MODIFIED Requirements

### Requirement: Amendments are matched by text and never presented as cause
The detail SHALL list the amendments read for the dossier, whether for a case file or by software, whose proposed text, in the language shown, contains the added words (additions of at least 24 letters and digits) or is at least 90% the same as the later paragraph, each with its sponsors as printed, a link to the proposed text, and the plenary decisions stored for it. An amendment stored as not read SHALL match nothing. The detail SHALL say of an amendment read by software that it was, and SHALL state that a match shows where wording was proposed and not that it was adopted. Differences of line-end hyphens, spacing and quotation marks SHALL NOT prevent a match.

#### Scenario: Wording taken from an amendment
- **WHEN** an added paragraph stands word for word in the proposed text of amendment 1
- **THEN** amendment 1 is listed with a link to that proposed text

#### Scenario: A short added word
- **WHEN** the only addition is one short word that also occurs in an amendment
- **THEN** no amendment is listed on that ground

#### Scenario: Nothing matches
- **WHEN** no amendment proposes the wording
- **THEN** the detail says so and points to the committee report documents of the dossier, if any

#### Scenario: Amendment read by software
- **WHEN** the matching amendment was read by the bulk step
- **THEN** it is listed with the statement that software read it and no editor checked it
