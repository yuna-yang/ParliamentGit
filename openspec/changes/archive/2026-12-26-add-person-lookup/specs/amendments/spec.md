## MODIFIED Requirements

### Requirement: Narrow sponsor link
For a sheet of a case file, a sponsor named in a heading SHALL be linked to an author listed for that sheet only when exactly one listed author's family name equals the printed name; otherwise no link SHALL be made and a review item SHALL be opened. For a sheet read by software no link to a listed author SHALL be made: a sponsor is stored as the name the heading prints, and the pages and the data SHALL give the heading and the signature lines as printed and SHALL NOT join a name to a listed author or a political group. After `match_names`, a printed name of such a sheet MAY be shown joined to a person of the legislature's roster, by the rules of the person lookup and with the words "matched by software, not checked by an editor", and every name not joined SHALL be shown as printed with the reason. A heading that names the government names no member. The page SHALL print the heading and the signature lines as printed and SHALL add no party to a name.

#### Scenario: Name not among the listed authors
- **WHEN** the heading of a sheet of a case file names a member the dossier page does not list for the sheet
- **THEN** the amendment is stored without a link and a review item names the sponsor

#### Scenario: Sheet read by software whose dossier page lists the author with a group
- **WHEN** a sheet read by software is headed "Nr. 1 van de heer Tester" and the dossier page lists "Cor, Tester" with a group as author of the sheet
- **THEN** the sponsor is stored as "Tester" without a link to the listed author, and the amendments page and the JSON list show the heading and the signature lines as printed and not that group

#### Scenario: Government amendment
- **WHEN** the heading reads "Nr. 2 van de regering"
- **THEN** no sponsor is stored and the page shows the heading and the minister's signature line as printed, joined to no member

#### Scenario: Signature line joined to a person
- **WHEN** the names were matched and a signature line prints "Cor Van Tester (Groep A)", the name of exactly one person of the legislature
- **THEN** the line is shown as printed, followed by a link to that person's page and the words "matched by software, not checked by an editor"
