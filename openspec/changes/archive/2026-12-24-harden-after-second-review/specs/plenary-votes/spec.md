## ADDED Requirements

### Requirement: A republished report leaves a trace on every dossier it affects
When a report is found changed at the source during the import of one dossier, the records read from the earlier copy SHALL be replaced, and every other dossier that had records from that sitting SHALL receive an open review item saying so. The votes page of such a dossier SHALL show that message and SHALL NOT say that no votes are stored.

#### Scenario: Two dossiers share a sitting
- **WHEN** dossier A is imported after the report of a sitting changed, and dossier B also had votes from that sitting
- **THEN** dossier B has an open review item naming the sitting and dossier A, and its votes page shows it

### Requirement: A question far from its vote is sent to review
When the question printed for a vote stands more than eight paragraphs before the vote marker, the system SHALL open a review item asking an editor to confirm that it is the question of this vote.

#### Scenario: Distant question
- **WHEN** a vote marker follows its "Stemming over" sentence by twelve paragraphs
- **THEN** the decision is stored and a review item is opened for it

### Requirement: Plenary page is limited to the dossier
The plenary record page of a dossier SHALL show only the paragraphs of agenda items in which the dossier has a decision or a speaker, and the annexes of its own votes.

#### Scenario: Another dossier's item in the same sitting
- **WHEN** paragraphs of another dossier's agenda item are stored for the same sitting
- **THEN** they do not appear on this dossier's plenary page
