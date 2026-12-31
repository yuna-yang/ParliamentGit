## MODIFIED Requirements

### Requirement: The printed parts of a main document are marked from its headings
The system SHALL mark the parts of the stored main document of a bill (memorandum, commentary on the articles, preliminary draft, impact analysis, opinion of the Council of State, the bill, coordination tables, annex) from the headings printed after its first page, in Dutch and in French, by a deterministic reader that states its version. A heading of the memorandum, the commentary, the opinion, the bill or an annex SHALL open a part only when printed in capitals. A heading of the preliminary draft not printed in capitals SHALL open a part only when the line that says it was submitted to the Council of State stands with it: in the heading itself, or as the first line or two of one of the next three blocks. The opinion SHALL also be opened by the name of the Council of State's section with "ADVIES" or "AVIS" and its number; an "ADVIES NR." that does not name the Council of State SHALL open no opinion. Once the bill is marked, its words inside a coordination or concordance table SHALL open no second bill, unless they are numbered ("WETSONTWERP (II)") or the King's name follows. A part SHALL be opened by a block that is one of those headings and nothing else; and the preliminary draft also by a block whose first line is its heading in capitals ("VOORONTWERP VAN WET", "AVANT-PROJET DE LOI", with or without a number) followed at once by the line that says it was submitted to the Council of State ("onderworpen aan het advies van de Raad van State", "soumis à l'avis du Conseil d'État"), on one line or wrapped over two, whatever stands under those lines; only those lines SHALL be stored as the heading of the part. A document in which no known heading is printed SHALL be stored as refused with the reason. Article headings printed in the general part of the memorandum, outside a part headed as the commentary, SHALL be counted and noted as not read, and the reading SHALL then count as read in part. Every reading SHALL be stored with origin "software".

#### Scenario: Government bill
- **WHEN** a main document prints the memorandum, the commentary, the preliminary draft, the opinion and the bill under their headings in both languages
- **THEN** five parts are marked in that order, each with its headings in both languages

#### Scenario: The cover and a sub-heading in lower case
- **WHEN** the first page prints "WETSONTWERP" and the opinion prints "Memorie van toelichting" in lower case
- **THEN** neither opens a part

#### Scenario: Article headings in the memorandum
- **WHEN** a members' bill prints "Art. 2" and "Art. 3" in its explanation with no commentary heading above them
- **THEN** nothing under them is stored as a passage and the reading notes 2 article headings not read

#### Scenario: The draft's heading with its title in the same block
- **WHEN** a block prints "VOORONTWERP VAN WET", "onderworpen aan het advies van de Raad van State" and then the title of the draft on its further lines
- **THEN** the preliminary draft starts at that block, the commentary ends before it, and the heading of the part does not hold the title

#### Scenario: The draft's heading in lower case with its submission line
- **WHEN** blocks print "Voorontwerp van wet", "Avant-projet de loi" and then "onderworpen aan het advies van de Raad van State"
- **THEN** the preliminary draft starts at the first of them

#### Scenario: The same words where no draft is headed
- **WHEN** "Voorontwerp van wet" in other letters than capitals is a sub-heading inside the opinion, a field value of the impact-analysis form or the subject line of an annexed note, and no submission line follows
- **THEN** it opens no part, and the part around it runs on

#### Scenario: The title of a draft without the submission line
- **WHEN** a block of an impact analysis or an annex starts with "VOORONTWERP VAN WET TOT OMZETTING" and prints no submission line after it
- **THEN** it opens no part

#### Scenario: The opinion under the name of the section
- **WHEN** a block prints "RAAD VAN STATE AFDELING WETGEVING" and "ADVIES 79.182/2-3 VAN 13 MEI 2026" (56K1593001)
- **THEN** the opinion starts there

#### Scenario: The columns of a concordance table
- **WHEN** a table behind the bill prints "WETSONTWERP" over the column of the bill's articles (56K1951001)
- **THEN** the table's part runs on and one bill is marked

#### Scenario: A second bill behind the coordinated text
- **WHEN** "WETSONTWERP (II)" stands behind the coordinated text of the first bill
- **THEN** a second bill is marked there
