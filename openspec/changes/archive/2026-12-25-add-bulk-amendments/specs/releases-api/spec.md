## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: The JSON says who read each amendment
Every amendment in the dossier's answer and in the list of amendments SHALL carry `origin` ("software" or "editor"), `not_read` (empty, or the reason its text was not placed), `sub_amendment_of` and the signature lines as printed, besides the reader's version. Adding these fields SHALL NOT change the layout version.

#### Scenario: Amendment read in bulk
- **WHEN** the working copy of a bulk dossier with a read sheet is requested
- **THEN** each amendment has origin "software" and an empty `not_read`
