# article-discussion Specification

## Purpose
Show beside a changed paragraph what the Chamber's own documents print under its article number (the commentary on the articles, the opinion of the Council of State, the committee report), tied by the printed heading alone and only in the numbering of the version it speaks of; read committee reports in bulk; list and count everything that is not shown or not read; and never say that a passage is the reason for a change.

## Requirements

### Requirement: The printed parts of a main document are marked from its headings
The system SHALL mark the parts of the stored main document of a bill (memorandum, commentary on the articles, preliminary draft, impact analysis, opinion of the Council of State, the bill, coordination tables, annex) from the headings printed after its first page, in Dutch and in French, by a deterministic reader that states its version. A heading of the memorandum, the commentary, the opinion, the bill or an annex SHALL open a part only when printed in capitals. A document in which no known heading is printed SHALL be stored as refused with the reason. Article headings printed in the general part of the memorandum, outside a part headed as the commentary, SHALL be counted and noted as not read, and the reading SHALL then count as read in part. Every reading SHALL be stored with origin "software".

#### Scenario: Government bill
- **WHEN** a main document prints the memorandum, the commentary, the preliminary draft, the opinion and the bill under their headings in both languages
- **THEN** five parts are marked in that order, each with its headings in both languages

#### Scenario: The cover and a sub-heading in lower case
- **WHEN** the first page prints "WETSONTWERP" and the opinion prints "Memorie van toelichting" in lower case
- **THEN** neither opens a part

#### Scenario: Article headings in the memorandum
- **WHEN** a members' bill prints "Art. 2" and "Art. 3" in its explanation with no commentary heading above them
- **THEN** nothing under them is stored as a passage and the reading notes 2 article headings not read

### Requirement: A passage is tied to an article by its printed heading alone
The system SHALL cut the commentary, the opinion, and the article-by-article discussion and the votes part of a committee report into passages at article headings that stand on a line of their own ("Art. 5", "Artikel 5", "Artikelen 5 tot 9", "Article 1er", "Art. 5 à 9", "Art. 4/1 (nieuw)", "Enig artikel"). A passage SHALL run from its heading to the line before the next article heading of its language, a division heading or a line of asterisks. The article numbers of a passage SHALL be those its heading prints, in one spelling; a range of whole numbers SHALL be the numbers it spans, and a range between numbers that are not whole SHALL be its two ends, marked as such. A number inside a sentence SHALL NOT be a heading, and no passage SHALL be tied to an article by its wording.

#### Scenario: A range
- **WHEN** a heading prints "Artikelen 5 tot 9"
- **THEN** the passage is tied to articles 5, 6, 7, 8 and 9

#### Scenario: A reference in a sentence
- **WHEN** a line "Art. 6" stands between a line that ends with a comma and a line that starts in lower case
- **THEN** it opens no passage

### Requirement: A passage stands beside a change only in the numbering it speaks of
The system SHALL store for each part whose article numbers its passages follow: the commentary those of the bill printed in its document, when the document prints one commentary and one bill; the opinion those of the preliminary draft, always; a plain committee report those of the dossier's single main document when it names the first reading or no reading and no adopted text precedes it, and those of the articles adopted at first reading when it names the second reading and the dossier page lists exactly one such document as the last adopted text before it. An opinion SHALL be shown beside the bill's paragraphs only when the document prints one draft, one opinion and one bill and the draft and the bill print the same number of articles in both languages, divided alike over their chapters, and SHALL then be named with the words "numbers of the preliminary draft". In every other case the numbering SHALL be stored as not established with the reason, and the passages SHALL be listed on the dossier's Discussion page, counted, and shown beside no change. The numbers of the draft SHALL never be translated into those of the bill.

#### Scenario: A draft numbered otherwise
- **WHEN** the preliminary draft prints 5 articles and the bill 4
- **THEN** the opinion's passages are listed with that reason and stand beside no paragraph

#### Scenario: Second reading
- **WHEN** a report of the second reading follows document 002 "ARTIKELEN BIJ 1E STEMMING AANGENOMEN"
- **THEN** its passages follow the numbers of document 002

#### Scenario: Adopted text before a report that names no reading
- **WHEN** an adopted text precedes a report that names no second reading
- **THEN** the numbering of the report is not established

### Requirement: A committee report is read for its discussion of the articles and its vote sentences
The system SHALL read from a stored committee report the reading its first page names (first, second, or none when it names neither or both), its parts under Roman numerals in capitals, the passages of the parts headed as the article-by-article discussion or as the votes, and the sentences in those parts that print a vote of the committee on an article, an amendment or the text, kept as printed with what they name first. The discussion SHALL end at the rapporteur's signature or at the heading of an annex or a note of the legal service; article headings behind it SHALL be counted and not read. A report that prints article headings and no part headed as their discussion SHALL be stored as refused. No result SHALL be derived from a vote sentence and none SHALL be joined to an amendment or a member.

#### Scenario: Votes under an article
- **WHEN** "Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding." stands under "Art. 2"
- **THEN** the sentence is stored as printed, under the passage of article 2, naming an article

#### Scenario: The whole text
- **WHEN** "Het gehele wetsontwerp wordt aangenomen met 10 tegen 4 stemmen." stands after "* * *"
- **THEN** it is stored under no article

### Requirement: The committee reports are brought in by a bounded, resumable command
A command taking a legislature SHALL obtain the PDF of every document the dossier page lists as a committee report (VERSLAG, AANVULLEND VERSLAG) of the dossiers that have a comparison, through the bounded fetcher at its pace, from the archive when a copy is there, store its text and read it, one document per transaction, with a JSONL log line per report. `--dry-run` SHALL print how many reports are listed, up to date, to read without a request and to ask of the site, and how long that takes, and SHALL request and write nothing. A report up to date SHALL be skipped; a report whose stored text was read by an older reader SHALL be read again without a request. Dossiers with a case file SHALL NOT be touched. The command SHALL end with an error when a request failed, a file could not be read, or a report's discussion was refused or read in part.

#### Scenario: Second run
- **WHEN** the command runs again after a run that stored every report
- **THEN** it requests nothing and counts every report as up to date

#### Scenario: Refused discussion
- **WHEN** a report prints article headings under its general discussion only
- **THEN** it is stored as refused with the reason, nothing under those headings is stored, and the command ends with an error

### Requirement: Stored texts are read and the changed paragraphs counted by a command that asks nothing
A command taking a legislature SHALL read every stored main document of a bill and every stored committee report that the running readers have not read, without a request, and SHALL store for every dossier with two or more versions and each language how many paragraphs of the earliest version are reworded or removed in the latest and how many of them have a passage shown beside them. A stored count SHALL be written again when the versions compared, the code that counts or a reading of the dossier changed. A legislature of which nothing is stored SHALL be refused.

#### Scenario: Counted
- **WHEN** the only reworded paragraph stands under article 2 and the commentary prints a passage under "Art. 2"
- **THEN** the count for that language is 1 of 1

### Requirement: A Discussion page per dossier and a page per passage
Each dossier SHALL have a Discussion page, linked from its tabs, that lists every stored passage by article number as printed, with its document, part, language, page of the official PDF and the vote sentences in it; says whose article numbers each part follows and which parts are listed only; lists the vote sentences printed under no article; and lists what was not read (refused readings, notes, parts without article headings, texts not read yet, documents without stored text, and what is never read). Each passage SHALL have a page that prints it as stored, with the page of the official PDF. Both SHALL say that the passages were found by software and checked by no editor, and neither SHALL say that a passage is the reason for a change.

#### Scenario: Passage page
- **WHEN** a reader opens the passage of the commentary under "Art. 2"
- **THEN** the page prints it up to the line before "Art. 3" and links to its page of the official PDF
