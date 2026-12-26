# person-lookup Specification

## Purpose
One person behind each printed name, only where the evidence allows it: the member register read from the Chamber's data service, the roster of a legislature, the rules that join a printed name to exactly one person, and what is never stored about a person.

## Requirements

### Requirement: The member register is read from the Chamber's data service and stored with its notice
The system SHALL offer `manage.py read_register <legislature>`, which asks the Chamber's data service, only through the bounded fetcher and its host allowlist and at the pause of the Chamber's site, for the list of political groups, the list of plenary bodies and each such body of the legislature, within a request limit checked before the bodies are asked for. Every answer SHALL be stored as a snapshot of its exact bytes with a rights note that the service calls its data test data. The dated lines of the legislature (seat in the plenary assembly or membership of a group, the name, the label of the body as printed, begin, end, status and function) SHALL be replaced only when every body was read; an answer in another layout, a failed request or an answer about another body than the one asked for SHALL stop the step and leave the stored lines. A line that names no person SHALL be listed as not read with the reason.

#### Scenario: One body cannot be read
- **WHEN** the service fails on the third political group
- **THEN** the command ends with an error and the lines stored before stay as they were

#### Scenario: Placeholder line
- **WHEN** a group lists a line whose name is ". , N"
- **THEN** the line is reported as not read because it names no person, and no person is made from it

### Requirement: Nothing but names, keys, dates and labels is stored about a person
The system SHALL read into its tables, show and publish about a person only the name as printed, the Chamber's keys, and the labels and dates the register prints for a seat or a group. It SHALL NOT read into its tables, show or publish a date or place of birth, an address, telephone or e-mail, a photograph, a form of address, a sex or language group, or a profession, even where a source offers them, and SHALL NOT ask the service for the record of a person. The answers of the service SHALL be stored whole, as the exact bytes it sent, like every stored copy; the documentation SHALL say that these stored copies carry fields the site does not read, among them a language code per line.

#### Scenario: Answer that carries more
- **WHEN** an answer of the service holds a birth date and an e-mail address on a line
- **THEN** neither is read, and the tables of persons have no field that could hold them

#### Scenario: Language code in a stored answer
- **WHEN** an answer of the service prints a language code on a line of a seat
- **THEN** the answer is stored whole as a snapshot, and no table of persons, page or data file holds the code

### Requirement: The roster of a legislature joins two keys by name only
The roster of a legislature SHALL be made from the persons the register lists in its plenary assembly and the member keys on stored author lines of the legislature's dossier pages, with every name form each source prints. A member key and a number of the register SHALL be one person only when exactly one person on each side bears the same full name; a number SHALL never join two records by itself. A person listed in a group and never in the plenary assembly SHALL NOT be on the roster. A person only the register lists SHALL get the address `actr_<number>`, which SHALL lead to the member key's page once a dossier page prints a key for that person. A join SHALL stand only while the names make it: when a later run finds that the names of the legislature no longer pair a member key with the number of the register it holds (the name changed, or is now borne by two), the join SHALL be undone, the number SHALL become a person of the register again, and the run SHALL report it as a problem that ends the command with an error after the names are matched.

#### Scenario: Names no longer pair a held join
- **WHEN** member key 00972 was joined to number 930 because both printed "Cor Van Tester", and the register read again prints number 930 as "Van Testerling, Corin"
- **THEN** key 00972 holds no number of the register and keeps the name its dossier pages print, number 930 is the person `actr_930`, and the command ends with an error that says the join was undone

#### Scenario: Key equal to another person's number
- **WHEN** a dossier page prints key 07109 for "Zed Other" and the register's number 7109 is "Dan Sample"
- **THEN** they are two persons

### Requirement: A printed name is joined to a person only when exactly one person fits
`match_names <legislature>` SHALL join every name the stored documents of the legislature print (signature lines under amendments, names in their headings, names under plenary votes) by one function to a person of the roster, setting aside only case, accents, spacing, hyphens, the order of the names, a courtesy title, a group in brackets, "c.s." and printed initials. It SHALL accept a fit only when exactly one person of the roster fits. More than one fit SHALL be stored as ambiguous with the candidates; a name printed with a title of the government SHALL be stored as government and joined to no member, whoever bears the name; text that does not read as a name SHALL be stored as not a name; a name nobody has SHALL be stored as none, with the persons whose family name it shares or of whose name it is a part. Spelling SHALL never be corrected. For each distinct printed text the status, the person, the fit, the reason in words, the candidates, the method version, the origin "software" ("matched by software, not checked by an editor") and how often each place prints it SHALL be stored; the command SHALL print, per place and status, the distinct texts, the times printed and the share.

#### Scenario: Minister with a member's name
- **WHEN** an amendment of the government is signed "De minister van Justitie, Dan Sample" and Dan Sample sat in the legislature
- **THEN** the line is stored as government and joined to nobody

#### Scenario: Family name two persons share
- **WHEN** a heading prints "Sample" and the roster holds Bea Sample and Dan Sample
- **THEN** the name is stored as ambiguous with both as candidates and joined to neither

#### Scenario: Misspelt name
- **WHEN** a signature line prints "Bea Sampel" and nobody of the roster has that name
- **THEN** it is stored as none and is on no person's list

#### Scenario: Name under a vote
- **WHEN** a vote annex prints "Van Tester Cor" and the roster holds Cor Van Tester
- **THEN** the ballot is linked to him through the printed name, and no table of the votes is changed
