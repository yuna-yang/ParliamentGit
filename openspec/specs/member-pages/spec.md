# member-pages Specification

## Purpose
TBD - created by archiving change add-member-pages. Update Purpose after archive.

## Requirements

### Requirement: Members are listed from the author lines that carry a Chamber key
The members page SHALL list each distinct member key found on stored author lines once, with the name most often printed, every party printed with it, the number of bills and proposals and the number of all documents the key is printed on, sorted by family name. It SHALL filter by words of a printed name. Authors printed without a key SHALL NOT be listed, and the page SHALL say so and give the number of author lines without a key.

#### Scenario: Government as author
- **WHEN** a document is printed with "Gouvernement/Regering" as author and no link
- **THEN** no member entry exists for it

### Requirement: A member's page shows the documents the member is printed on
The page of a member key SHALL list the documents by kind, newest first with undated documents last, fifty to a page, one row per document with its dossier, code, type label as printed and the member's place or places in the printed list of authors. It SHALL link to the profile on the Chamber's site and state that it is not a full record of the member's work. An unknown or malformed key SHALL answer 404.

#### Scenario: Unknown key
- **WHEN** the address names a key no stored line carries
- **THEN** the answer is 404

#### Scenario: Printed twice on one document
- **WHEN** a member is printed at two places on one document
- **THEN** the document is listed and counted once, with both places

### Requirement: A report is never presented as a bill
A document whose type label contains VERSLAG SHALL be listed and counted as a report, also when it is the main document of its dossier, with the note that the Chamber prints the rapporteur as author.

#### Scenario: Report as main document
- **WHEN** a member is printed on a main document labelled "VERSLAG - KAMER"
- **THEN** it appears under reports and is not counted among the member's bills and proposals

### Requirement: Parties are shown as printed without a claim of membership
Each party text printed with the key SHALL be shown with the number of author lines it is printed on and with the dossier whose stored page last printed it and the day that page was read, and the page SHALL state that the site does not say which party the member belongs to or when that changed.

#### Scenario: Two party texts
- **WHEN** a member's lines print two different parties
- **THEN** both are shown with their number of lines and where and when each was last printed, and no period of membership is stated

### Requirement: A member page lists what software joined to the person, and how complete that is
When the person lookup holds the person, the member page SHALL list, besides the documents the dossier pages print the member key on, the amendments under which a signature line was joined to the person and the ballots whose printed name was joined to the person, each as printed with its sheet or sitting, newest first, fifty to a page. It SHALL say that the joins are made by software and not checked by an editor, that a name not joined to exactly one person is on no list, and, per legislature, how many signature lines and ballots are stored and how many of them were joined to one person. It SHALL show no score, rank, share of votes, figure per answer, attendance or comparison with other persons, and no aggregate per party.

#### Scenario: Signed amendments
- **WHEN** two signature lines under stored amendments were joined to a member
- **THEN** the page lists both amendments with the line as printed and links to the amendments page

#### Scenario: Ballots
- **WHEN** a name under a stored vote was joined to the member
- **THEN** the page lists the sitting, the vote, the answer as printed and the name as printed, and counts nothing per answer

#### Scenario: A ballot in a vote whose figures the report prints twice
- **WHEN** a ballot joined to the member is in a vote whose stored conflicts include counts, a total or the members who took part
- **THEN** the ballot is marked "(the report prints this vote's figures twice, differently: see the vote)"; a vote whose only conflict is the document numbers of its Dutch and French question (unit references) gets no such mark

### Requirement: The register's lines are shown as what the service printed
The member page SHALL list the lines of the member register about the person (seat in the plenary assembly, membership of a group) with the label, begin and end as printed, the day the answer was read, and the service's notice that its data are test data, not necessarily complete or up to date, and SHALL say that the site does not say which group the person belongs to today.

#### Scenario: Change of group
- **WHEN** the register lists a member in Groep A until 19 January 2026 and in Groep B from 20 January 2026
- **THEN** both lines are shown with their dates, and no group is shown as the member's current group

### Requirement: A person only the register lists has a page
A person of a roster for whom no stored dossier page prints a member key SHALL have a page at `/m/actr_<number>/` that says the name comes from the member register and lists no document as theirs; it SHALL carry no link to a profile on the Chamber's site.

#### Scenario: Former member
- **WHEN** the register lists a person in the plenary assembly whom no dossier page links
- **THEN** that person's page exists, names the register as its source, and lists the signatures joined to the person

### Requirement: A remark printed after a vote is named beside the ballot
A ballot on a member's page SHALL say that the report prints a remark after the vote when one is stored, whatever else is said of the vote.

#### Scenario: The report corrects an answer
- **WHEN** the report prints after a vote that the member voted otherwise
- **THEN** the member's ballot carries the note and links to the vote

### Requirement: Persons on no author line can be found
The members page SHALL list, apart from the members, the persons of the stored roster who are on no author line with a profile link, and its search and the filter of the start page SHALL find them by name.

#### Scenario: A minister
- **WHEN** a reader searches the name of a person whom only the register and the votes name
- **THEN** the answer links to that person's page
