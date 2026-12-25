## ADDED Requirements

### Requirement: Comparison pinned to a release
For a release that holds two or more text versions, the system SHALL serve a comparison and the detail of one change at an address under the release, with the same parameters as the working comparison, computed only from the texts frozen in the release. The page SHALL say that the texts are frozen and the marking is made by the running comparison software. The working comparison SHALL show that address when the latest release of the dossier holds exactly the texts compared, and SHALL NOT show it otherwise.

#### Scenario: Working copy changed afterwards
- **WHEN** the text of a version is changed after release 1 was published
- **THEN** the comparison under release 1 still shows the frozen wording, and the working comparison no longer offers release 1 as its permanent link

#### Scenario: Release without versions
- **WHEN** a release holds fewer than two text versions
- **THEN** its comparison address answers "not found" with an explanation

### Requirement: Paged lists
The JSON interface SHALL serve, by GET only, lists of the dossiers of a legislature, the documents of a dossier, the text versions of a dossier, the roll calls of a dossier with their ballots, and the members of a legislature as printed on author lines. Each list SHALL have a fixed order, take `page` and `page_size` (default 50, at most 200), and return the total count, the page, and the addresses of the next and previous page. A malformed, unknown, repeated or too large parameter SHALL be refused with "bad request"; a page past the end SHALL answer "not found". The existing endpoints SHALL keep their output.

#### Scenario: Following next
- **WHEN** a client reads a list with `page_size=2` and follows `next` until it is null
- **THEN** it has received every entry exactly once, in the stated order

#### Scenario: Too large a page
- **WHEN** a client asks for `page_size=100000`
- **THEN** the answer is "bad request" and names the largest page size
