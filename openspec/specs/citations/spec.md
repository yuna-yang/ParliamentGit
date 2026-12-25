# citations Specification

## Purpose
References a reader can copy for a paragraph of a document text, a change between two versions and a roll-call vote, built by the server from stored facts only.

## Requirements

### Requirement: A reference is built from stored facts only
The system SHALL build a reference for a paragraph of a stored document text, for one change of a comparison and for a roll-call vote on the server, from stored records only: the Chamber's document code or the sitting and vote number, the title and type label as printed, the page of the PDF and the paragraph anchor, the language, the official URL of the source, the date the stored copy was retrieved, the snapshot digest and this site's address for the thing cited. It SHALL NOT be offered for a paragraph, change or vote the site does not hold.

#### Scenario: A paragraph
- **WHEN** a reader asks for the reference of block p1-2 of document 001
- **THEN** the reference names the document code, the dossier title as printed, page 1 of the PDF, anchor p1-2, the block's language, the PDF's official URL, the retrieval date and the digest

#### Scenario: A paragraph that is not stored
- **WHEN** the address names a block the document's stored text does not contain
- **THEN** the answer is "not found" and no reference is shown

#### Scenario: Malformed address
- **WHEN** the address has no block, a block that is not an anchor, or a parameter the page does not know
- **THEN** the answer is "bad request" with an explanation

### Requirement: Five forms from one value
Each reference SHALL be offered as plain text in English, Dutch and French and as BibTeX and CSL-JSON, all rendered from the same value. The sentence SHALL show the first 12 characters of the digest; the full digest SHALL be shown beside it and SHALL be in the BibTeX and CSL-JSON forms.

#### Scenario: Machine formats
- **WHEN** the reference of a paragraph is shown
- **THEN** the CSL-JSON parses as JSON and holds the official URL, the retrieval date and the full digest, and the BibTeX entry has the same URL and date

### Requirement: A release is named only when it holds the fact
A reference SHALL name a release and give its address only when the latest release of the dossier holds the same fact, read from the same stored copy. For a paragraph: the release froze that paragraph, with the same anchor and the same words, inside one of its text versions, from the PDF with the same digest. For a roll call: the release froze the same counts and the same names under each choice, from the report with the same digest. For a change: the release froze exactly the paragraphs of both compared versions, from the same copies of every PDF the reference cites. Otherwise the reference SHALL say that the address is a working copy that may change.

#### Scenario: No release
- **WHEN** the dossier has no release
- **THEN** every form says the address is a working copy and names no release

#### Scenario: Release holds the vote
- **WHEN** a release of the dossier holds the roll call with the same counts and names, read from the report with the same digest
- **THEN** the reference names that release and gives its permanent address

#### Scenario: Paragraph outside the frozen versions
- **WHEN** a paragraph is cited that is in none of the release's text versions, although the release recorded the digest of its PDF
- **THEN** the reference names no release and says the address is a working copy

#### Scenario: Paragraph inside a frozen version
- **WHEN** a paragraph is cited that a text version of the latest release holds with the same anchor and words
- **THEN** the reference names the release, and the cite page names that version and links to the data of the release

#### Scenario: Anchor names other words now
- **WHEN** the stored text was read again and the anchor of a frozen paragraph now carries other words
- **THEN** the reference names no release

#### Scenario: Report stored again
- **WHEN** the report of the sitting is stored with another digest than the release froze, or a name under a choice differs, and the counts are the same
- **THEN** the reference of the vote names no release

### Requirement: The document that states two texts are the same is cited
When a compared version is a pointer (its document states that its text is identical to the text printed in another document), the reference of a change SHALL name the document the text is printed in and each document that makes such a statement with the paragraph of the statement, and SHALL list the official URL, retrieval date and digest of each of them, on the working pages and under a release alike.

#### Scenario: Plenary text identical to the committee's
- **WHEN** a change between the bill and the plenary version is cited and document 005 states that its text is identical to the text in document 004
- **THEN** the sentence says the text is printed in document 004 and that document 005 states so at its paragraph, and the sources list documents 001, 004 and 005

### Requirement: Software-found versions are cited as such
The reference of a change between versions found by software SHALL say, in every form, that the versions were found by software and not checked by an editor.

#### Scenario: Bulk dossier
- **WHEN** a change of a dossier with detected versions is cited
- **THEN** the English, Dutch and French sentences, the BibTeX note and the CSL-JSON note carry that statement

### Requirement: Cite works without scripts
The reference SHALL be readable text without JavaScript: a page of its own for a paragraph, reached by a link beside every paragraph anchor, and a details element for a change and for a vote. Copying to the clipboard SHALL be an enhancement loaded from a static script file; no inline script SHALL be used.

#### Scenario: Every paragraph has the link
- **WHEN** a document text page is shown
- **THEN** each block's anchor is followed by a link to the reference of that block

#### Scenario: Script policy
- **WHEN** a page with a reference is served
- **THEN** it contains no inline script and loads the copy script from the site's static files
