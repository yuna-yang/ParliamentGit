# data-downloads Specification

## Purpose
CSV files of the stored records for reuse, with the source of every row, a data dictionary made from the same definition, and the terms of reuse.

## Requirements

### Requirement: One CSV per table
The system SHALL offer, by GET only, a CSV file for dossiers, documents, text versions, amendments, roll calls and ballots, and for the paragraphs of one dossier named in the address. Each file SHALL be UTF-8 with a header row and ISO dates, SHALL be produced as a stream without holding the table in memory, and SHALL carry on every row the official URL and the digest of the stored copy the row was read from. The amendments file SHALL have one row per amendment found on a sheet whose text is stored, read or not, with its heading and signature lines as printed, its target, instruction, proposed wording and justification per language, the reason when it was not read (its text columns then empty), the reader's version and the origin.

#### Scenario: Documents
- **WHEN** the documents file is requested
- **THEN** the first line is the header and each following line is one document with the URL and digest of the dossier page that lists it

#### Scenario: Paragraphs need a dossier
- **WHEN** the paragraphs file is requested without a dossier, or with a parameter the file does not take
- **THEN** the answer is "bad request" with an explanation; an unknown dossier is "not found"

#### Scenario: Dossier value with a line end
- **WHEN** the dossier value is a code followed by a line end or any other character
- **THEN** the answer is "bad request", and the file name in an answer is always made from the stored code

#### Scenario: Amendments read by software
- **WHEN** the amendments file holds an amendment read in bulk and one that was not read
- **THEN** both rows have origin "software" and the URL and digest of the sheet's PDF, and the second has its reason and no text

### Requirement: A slow reader receives the whole file
The web process SHALL be started so that the time a reader needs to receive an answer is not bounded by the limit after which a silent worker process is stopped: with threaded workers, not with workers that answer one request at a time.

#### Scenario: Container start command
- **WHEN** the container image starts the web process
- **THEN** it runs threaded workers with at least two threads each

### Requirement: Each row says who recorded it
Every file SHALL have a column saying whether the row was read or found by software and checked by no editor, or entered by an editor. Links an editor made SHALL be in columns named as the editor's.

#### Scenario: Detected and declared versions
- **WHEN** the text versions file holds a version declared in a case file and one found by software
- **THEN** the first has origin "editor" and the second "software" with the finder's version

### Requirement: Data dictionary from the same definition
The downloads page SHALL list every column of every file with a description, generated from the same definition that produces the files.

#### Scenario: Header equals dictionary
- **WHEN** a file is produced
- **THEN** its header is exactly the list of column names the page prints for that file

### Requirement: Cells cannot start a formula
A text cell that begins with `=`, `+`, `-`, `@`, a tab or a carriage return SHALL be written with a leading apostrophe, and the page SHALL say so.

#### Scenario: Title that starts with an equals sign
- **WHEN** a dossier title begins with `=`
- **THEN** its cell in the file begins with an apostrophe

### Requirement: Terms of reuse
The downloads page SHALL state that official acts carry no copyright in Belgium and that the files are this site's reading of them, and SHALL show the licence of the site's own compilation from configuration and say that it covers the files, the JSON interface, the feeds and the data dictionary. When the configuration names no licence, the licence SHALL be CC BY 4.0 with its address; a deployment MAY name another licence, or state that none is chosen, in which case the page SHALL say that the publisher has not chosen a licence yet. The repository SHALL hold a file that says what the licence covers and what it does not.

#### Scenario: No licence configured
- **WHEN** the page is opened on a site with no licence configured
- **THEN** it names CC BY 4.0 with a link to the licence

#### Scenario: Licence set to none
- **WHEN** the page is opened on a site whose configuration sets the licence name to nothing
- **THEN** it says the licence is not yet chosen by the publisher

#### Scenario: Another licence
- **WHEN** the configuration names another licence without an address
- **THEN** the page names that licence and links nowhere

### Requirement: A file of cross-checks
The system SHALL offer `/downloads/cross_checks.csv`, by GET only and made from the same definition as its data dictionary, with one row per stored cross-check: the dossier, the check, the document or language it is about, the verdict (for the rules check, which has one source, "holds", "broken" or "unanswered" and never "agree"; "conflict" where the sources differ), how many methods answered (for the rules check: how many rules could be tested), the summary, the reason class of a row that is not comparable, the values each source prints for a row whose sources differ (as JSON in one cell), the size of the difference, every method's name, version, answer, reason and shared input as JSON in one cell, when the row was made, origin "software", and the official URL and digest of the stored copy the row is about (the PDF of its document, or the dossier page for a row about the dossier as a whole).

#### Scenario: A row about a document
- **WHEN** the file holds the start-and-end check of a main document
- **THEN** the row names the dossier and the document, gives the verdict and the answers of all methods, and carries the URL and digest of the document's PDF

#### Scenario: A row about the dossier
- **WHEN** the file holds the rules check of a dossier page
- **THEN** the document cell is empty, the source is the dossier page, and the verdict is "holds" or "broken", not "agree"

#### Scenario: A row that is not comparable
- **WHEN** the file holds a row of a document that only points to another
- **THEN** its verdict is "unanswered" and its reason class "pointer", and its printed values are empty

### Requirement: A file of the votes read in bulk
The system SHALL offer a CSV file with one row per question put to a vote read in bulk from a plenary report, read or not: legislature, sitting, date, number of the vote, its form, whether it was read and the reason when not, its status ("annulled" when the report states the vote annulled, which then has no counts and no ballot row; "no-quorum" when the report states that the quorum was not reached, with the members who took part as the total at the vote), why its names are not printed where the report prints none, the values the report prints twice for it as JSON (empty when none), what of the question is not read and why, the question, agenda heading and result as printed, what was voted on with the printed words it was read from, the dossier numbers and references as printed and where they were printed, the counts printed with the list and at the vote, counts per language group where printed, printed remarks, the anchor in the official file, the reader's version, the origin "software", and the URL and digest of the stored report. A vote without any question in the body SHALL have one row. The ballots file SHALL hold the ballots of the votes read in bulk as well as those of case files, joined to the votes file by legislature, sitting and vote, and SHALL be produced without building a model object per row. The file of roll calls SHALL keep to the case files.

#### Scenario: Result applied to a further question
- **WHEN** two questions were put to one vote, the second by applying its result
- **THEN** the votes file has two rows with the same counts, the second marked as carried over

#### Scenario: Vote not read
- **WHEN** a vote was stored as not read
- **THEN** its row says so with the reason, its counts with the list are empty where none is printed, and the ballots file has no row for it

#### Scenario: A vote the report prints twice differently
- **WHEN** a vote was read with a printed total that is not the sum of its counts
- **THEN** its row is read, and the conflicts column names the unit, both values and their places

### Requirement: Files of the passages and of the committee vote sentences
The downloads SHALL offer a file with one row per stored passage (dossier, document, its type, part, part heading, reading, language, heading and articles as printed, whether only the ends of a range are listed, whose numbering it follows and why, pages, anchors, the path of its page, reader version) and a file with one row per vote sentence of a committee report (the sentence as printed, what it names first, the heading and articles it stands under, page, anchor, reader version), each with origin "software" and the source columns of its PDF. Neither file SHALL say that a passage led to a change or derive a result from a sentence. Both SHALL be offered only while the discussion is shown (article-discussion), and SHALL otherwise answer "not found".

#### Scenario: Rows
- **WHEN** the passages file is asked for
- **THEN** it has one row per stored passage, each with origin "software" and the digest of its PDF

### Requirement: The files give the outcome of each printed name, and the roster
The amendments file SHALL give, for each signature line in the order of `signed_printed` and separated the same way, the key of the person the line was joined to (empty when none), the outcome (matched, ambiguous, government, not-a-name, none; empty before the names were matched) and the reason, and the version of the rules. The ballots file SHALL give for each ballot the key, the outcome and the reason of its printed name. The outcomes SHALL be read once per file, not once per row. A file `roster.csv` SHALL give one row per name form of a person in a legislature with its source, the person's keys and the stored copy that prints it, and a file `register_lines.csv` one row per line of the member register with the label, begin and end as printed and the stored answer; its description SHALL say that the service calls its data test data and that a row says what it printed, not which group a person belongs to. No file SHALL hold other data about a person.

#### Scenario: Signature lines of one amendment
- **WHEN** an amendment is signed "Cor Van Tester (Groep A); Bea Sampel (Groep A); De minister van Justitie, Dan Sample" and the names were matched
- **THEN** its row gives the keys "00972; ; " and the outcomes "matched; none; government"

### Requirement: The paragraph table keeps unread passages apart
In the paragraph table a not-text block SHALL have an empty `text` and its reason in the column `not_read`; the column SHALL be empty for every other block. The column `page_margin` SHALL be `yes` for a not-text block of a page's top or bottom margin, a header or footer and no passage of the text, and empty for every other block.

#### Scenario: A coded passage
- **WHEN** a dossier's paragraph table holds a not-text block
- **THEN** its `text` is empty and `not_read` gives the reason

#### Scenario: A coded page number
- **WHEN** the table holds a not-text block of a page margin
- **THEN** its `page_margin` is `yes`

### Requirement: The documents file names a second copy
The documents table SHALL give, in a column of its own, the page a second copy of the document starts on in the PDF when the stored text leaves it out, and SHALL leave it empty otherwise; its page count SHALL be the pages stored.

#### Scenario: A doubled file
- **WHEN** a document's text leaves out a second copy from page 4
- **THEN** the row says 3 pages and 4 in that column

### Requirement: The paragraph table names footnotes
In the paragraph table the column `role` SHALL be `footnote` for a note at the foot of a column, with its text in `text`.

#### Scenario: A note
- **WHEN** a dossier's paragraph table holds a footnote
- **THEN** its `role` is "footnote" and its `text` holds the note
