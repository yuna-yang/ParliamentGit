# releases-api Specification

## Purpose
TBD - created by archiving change add-releases-and-api. Update Purpose after archive.

## Requirements

### Requirement: Frozen numbered releases
The system SHALL publish a release as a numbered, complete copy of what it states about a dossier, with a digest and a note, and SHALL refuse to change or delete a release.

#### Scenario: Data changes after publication
- **WHEN** the dossier is re-imported or corrected after release 1 was published
- **THEN** the page and JSON of release 1 are unchanged

#### Scenario: Attempt to rewrite
- **WHEN** code tries to update or delete a release
- **THEN** the operation is refused

### Requirement: Publication conditions
Publishing SHALL be refused when the case check fails, when the note is empty, when nothing changed since the dossier's previous release, or when review items are open, unless the editor explicitly allows publishing them as open, in which case the release SHALL list them. Items opened by the scheduled refresh for a failed step are not counted here and are never listed in a release or in the working data of a dossier.

#### Scenario: Open review items
- **WHEN** an editor publishes a case with an open review item without the explicit option
- **THEN** nothing is published and the message says how many items are open

#### Scenario: Item left by the scheduled refresh
- **WHEN** a dossier that now has a case file still has an open item from a failed request of the scheduled refresh
- **THEN** it is published without the explicit option, and the release counts and lists no point under review

#### Scenario: Nothing changed
- **WHEN** the export is identical to the previous release of the dossier
- **THEN** nothing is published

### Requirement: Permanent release page
Each release SHALL have a permanent page rendered only from its frozen copy, stating its number and date, that it does not change, whether a newer release exists, the documents, amendments and plenary decisions with their sources and digests, and any points that were under review.

#### Scenario: Newer release exists
- **WHEN** a reader opens release 1 after release 2 of the same dossier was published
- **THEN** the page says a newer release exists and links to it

### Requirement: Read-only JSON interface
The system SHALL serve, by GET only, a list of dossiers, the working copy of a dossier marked as changeable, a list of releases, and each release with its digest as ETag and immutable caching. Unknown dossiers or releases SHALL return "not found"; other methods SHALL be refused.

#### Scenario: Conditional request
- **WHEN** a client requests a release with its ETag
- **THEN** the answer is "not modified"

#### Scenario: Write attempt
- **WHEN** a client sends POST to any interface address
- **THEN** the answer is "method not allowed"

### Requirement: Complete conditional answers
A "not modified" answer for a release SHALL carry the ETag, caching and cross-origin headers of the full answer, and SHALL be given for a matching tag in a list, a weak tag, or `*`.

#### Scenario: Weak tag
- **WHEN** a client sends the release's tag in weak form
- **THEN** the answer is "not modified" with the same headers

### Requirement: Release page is safe against its own stored data
The release page SHALL link only to official hosts, as the working pages do, and SHALL show a fallback pointing to the JSON when the stored layout cannot be displayed.

#### Scenario: Unknown layout
- **WHEN** a release's stored data lacks parts the page needs
- **THEN** the page says so and links to the JSON of the release instead of failing

### Requirement: The JSON says who located each text version
Each text version in the working copy and in a release SHALL state its origin (declared by an editor, or detected by software) and, for a detected one, the finder version.

#### Scenario: Working copy of a bulk dossier
- **WHEN** the working copy of a dossier with detected versions is requested
- **THEN** each of its text versions has origin "detected" and names the finder

### Requirement: Comparison pinned to a release
For a release that holds two or more text versions, the system SHALL serve a comparison and the detail of one change at an address under the release, with the same parameters as the working comparison, computed only from the texts frozen in the release. The page SHALL say that the texts are frozen and the marking is made by the running comparison software. A release holds each paragraph without its printed line ends: the comparison under a release SHALL NOT read anything from line ends, SHALL compare a word broken at a line end and a heading printed inside a block as they stand in the frozen paragraphs, and its page SHALL say so and that the working comparison can show fewer changes. The page SHALL also say that a release made before notes at the foot of a page were left out holds them among its paragraphs and compares them. The working comparison SHALL show that address when the latest release of the dossier holds exactly the texts compared, read from the same stored copies of the PDFs, including each document whose statement makes a text the text of a compared version, and the working comparison read nothing from the line ends of the stored text; it SHALL NOT show it otherwise.

#### Scenario: Working copy changed afterwards
- **WHEN** the text of a version is changed after release 1 was published
- **THEN** the comparison under release 1 still shows the frozen wording, and the working comparison no longer offers release 1 as its permanent link

#### Scenario: Release without versions
- **WHEN** a release holds fewer than two text versions
- **THEN** its comparison address answers "not found" with an explanation

#### Scenario: Another copy of a PDF stored since
- **WHEN** the paragraphs compared equal the frozen ones but a PDF they were read from is now stored with another digest than the release recorded
- **THEN** the working comparison does not offer the release as its permanent link

#### Scenario: Working comparison read a line end
- **WHEN** the latest release holds exactly the texts compared, and the working comparison did not mark a word because it is broken at a stored line end
- **THEN** the working comparison does not offer the release as its permanent link, and the comparison under the release marks that word

#### Scenario: Released material after a change of the comparison software
- **WHEN** the comparison software is replaced by a version that reads line ends
- **THEN** the JSON of every release is the same bytes as before, and the rows and marking of the comparison under a release are the same as before

### Requirement: Paged lists
The JSON interface SHALL serve, by GET only, lists of the dossiers of a legislature, the documents of a dossier, the text versions of a dossier, the amendments of a dossier, the roll calls of a dossier with their ballots, and the members of a legislature as printed on author lines. Each list SHALL have a fixed order that leaves no two entries equal (documents by body, number and printed code; amendments by sheet and number), take `page` and `page_size` (default 50, at most 200), and return the total count, the page, and the addresses of the next and previous page. A malformed, unknown, repeated or too large parameter SHALL be refused with "bad request"; a page past the end, an unknown dossier and a legislature of which nothing is stored SHALL answer "not found". Every refusal of a list SHALL be JSON with an `error`. The existing endpoints SHALL keep their output.

#### Scenario: Following next
- **WHEN** a client reads a list with `page_size=2` and follows `next` until it is null
- **THEN** it has received every entry exactly once, in the stated order

#### Scenario: Too large a page
- **WHEN** a client asks for `page_size=100000`
- **THEN** the answer is "bad request" and names the largest page size

#### Scenario: Unknown dossier or legislature
- **WHEN** a client asks for a list of a dossier that is not stored, or of a legislature of which nothing is stored
- **THEN** the answer is "not found" as JSON with an `error`, not an HTML page

#### Scenario: Several documents under one number
- **WHEN** a dossier lists several Senate documents with the same number and a client pages through its documents
- **THEN** they come in the order of their printed codes, each exactly once

#### Scenario: Amendments of a dossier
- **WHEN** a client asks for the amendments of a dossier whose sheet holds two amendments
- **THEN** two entries come with the fields of the dossier's own answer, the code of the sheet and the stored copy of its PDF

### Requirement: The working copy carries the stored change counts
The working copy of a dossier SHALL list its current stored change counts: language, the two versions compared, the four counts and how many of the reworded differ only in their article number, how many words broken at a line end were set aside and in how many places a block was divided at a heading, whether the text is the same by statement, the reason when it could not be counted, the versions of the code that counted and the time of the count. A dossier without current counts SHALL have an empty list.

#### Scenario: Counted dossier
- **WHEN** the working copy of a dossier with stored counts is requested
- **THEN** it holds one entry per language with the counts, the two figures read from the line ends and the keys of the two versions

### Requirement: A release does not depend on the stored counts
A release SHALL NOT hold the stored change counts and its digest SHALL NOT depend on them: they are derived from the versions the release already holds, are deleted when the versions are stored again and are remade by a command. Making, losing or remaking them SHALL NOT make a dossier publishable as changed.

#### Scenario: Counted again after a release
- **WHEN** the counts of a dossier are made for the first time, or deleted and made again, after its release was published and nothing else changed
- **THEN** publishing is refused because nothing changed since that release

#### Scenario: Comparison under a release
- **WHEN** the comparison pinned to a release is opened for a dossier whose working copy has stored counts
- **THEN** the page shows no stored counts, and the working comparison shows them

### Requirement: The JSON says who read each amendment
Every amendment in the dossier's answer and in the list of amendments SHALL carry `origin` ("software" or "editor"), `not_read` (empty, or the reason its text was not placed), `sub_amendment_of` and the signature lines as printed, besides the reader's version. Adding these fields SHALL NOT change the layout version.

#### Scenario: Amendment read in bulk
- **WHEN** the working copy of a bulk dossier with a read sheet is requested
- **THEN** each amendment has origin "software" and an empty `not_read`

### Requirement: The working copy carries the cross-checks
The JSON answer for the working copy of a dossier SHALL hold a list `cross_checks` with, per stored cross-check of the dossier, the check, the document, the language, the verdict, the summary, the reason class of a row that is not comparable (`reason_class`, otherwise empty), the values each source prints for a row whose sources differ (`printed`, otherwise an empty list), the size of the difference, the methods with their versions, answers, reasons and shared inputs, and when the row was made. The list SHALL be empty until the cross-check command has run. A release SHALL NOT hold it: the rows are remade whenever the command runs.

#### Scenario: Before and after the command
- **WHEN** the working copy of a dossier is requested before and after `cross_check` ran
- **THEN** `cross_checks` is first an empty list and then holds one entry per stored row

#### Scenario: Release
- **WHEN** a release of the dossier is made
- **THEN** its content has no `cross_checks`

#### Scenario: A row that is not comparable
- **WHEN** a stored row is not comparable because the document only points to another
- **THEN** its entry has `reason_class` "pointer" and an empty `printed`

### Requirement: Paged lists of the votes read in bulk
The JSON interface SHALL serve, by GET only and with the paging and refusals of the other lists: the votes read in bulk of a legislature, read or not, each with its questions as printed (with what of a question is not read and why, or null), the printed references with the code of the stored dossier each names or null, its counts, its status ("annulled" when the report states the vote annulled: not read, no counts, no ballots; "no-quorum" when the report states that the quorum was not reached: read, with the members who took part; null otherwise), why its names are not printed or null, the values the report prints twice for it (a list, empty when none), origin and reader version, and the stored copy of the report (order: sitting number, then vote number); the ballots of one vote as printed names with their answer (order: name as printed; empty for an electronic count, a vote not read or a vote whose names are not printed; "not found" for a vote that is not stored); and the questions that print a dossier's number, each with its vote (order: date, sitting number, position in the report). The entry of a dossier in the list of dossiers SHALL link to its votes. The index SHALL name the three lists.

#### Scenario: Following next
- **WHEN** a client reads the votes of a legislature with `page_size=3` and follows `next`
- **THEN** it receives every vote once, in the stated order

#### Scenario: Ballots of an electronic count
- **WHEN** a client asks for the ballots of an electronic count
- **THEN** the list is empty

#### Scenario: Nothing stored
- **WHEN** a client asks for the votes of a legislature of which no sitting is stored, or the ballots of a vote that is not stored
- **THEN** the answer is "not found" as JSON with an `error`

### Requirement: Paged lists of the passages and the committee vote sentences of a dossier
The JSON interface SHALL offer, per dossier and paged as the other lists, the stored passages with their printed text block by block, whose numbering they follow and why, the vote sentences in them, the address of their page, the reader version, origin "software" and the source; and the vote sentences of the dossier's committee reports, as printed, with the heading they stand under. The index of the interface SHALL list both, and a dossier's links SHALL name them, only while the discussion is shown (article-discussion); otherwise both SHALL answer "not found" and neither is listed.

#### Scenario: Paged
- **WHEN** a client asks for the committee vote sentences of a dossier with a page size of 2
- **THEN** it receives 2 entries and the address of the next page

### Requirement: The lists give the outcome of each printed name
The list of a dossier's amendments SHALL give, beside the unchanged `signed_printed`, a list `signatories` with, for each signature line, the text, the outcome, the person's key (null when none), the method version, the origin and the reason; all null when the names were not matched yet. The list of the ballots of a vote SHALL give for each ballot `person` with the same fields, null when the names were not matched yet. The outcomes of one page SHALL be read in one query. The frozen release JSON SHALL NOT carry them.

#### Scenario: Ambiguous name under a vote
- **WHEN** the ballots of a vote are listed and "Sample" fits two persons
- **THEN** its entry has `person.status` "ambiguous", `person.key` null and the reason naming both persons

### Requirement: Text versions name what could not be read
A text version in a release and in the JSON interface SHALL list under `not_read` the anchor, page and language of each passage of it that could not be read (none for a page header or footer); a version that was read whole SHALL have no such key.

#### Scenario: A release with an unread passage
- **WHEN** a release is made of a dossier whose adopted version holds a not-text block
- **THEN** that version lists it under `not_read` and holds none of the reason in its paragraphs

### Requirement: The JSON and release pages say that a second copy is not stored
For a text that leaves out a second copy, the JSON and a new release SHALL give the page the second copy starts on and the note, and the release page SHALL show it. A text stored whole SHALL be given as before, so that what was frozen before is unchanged.

#### Scenario: A doubled file
- **WHEN** a document's text leaves out a second copy from page 4
- **THEN** its entry holds that page and the note

#### Scenario: A whole text
- **WHEN** a document's text is stored whole
- **THEN** its entry holds neither
