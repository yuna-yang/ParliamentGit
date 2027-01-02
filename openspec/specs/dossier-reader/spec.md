# dossier-reader Specification

## Purpose
Let a reader see what is known about one dossier, in order, with a way back to each official source, without overstating what the record shows.

## Requirements

### Requirement: Dossier overview page
The system SHALL serve `/d/<dossier>/` rendering the dossier title, milestone dates with their labels, and a chronological list of documents showing number, printed type label, filing date, distribution date, authors with party, a link to the official PDF and the digest of the snapshot it came from. The page SHALL be server-rendered HTML that works without JavaScript.

#### Scenario: Known dossier
- **WHEN** a reader opens `/d/55K3719/` after import
- **THEN** documents 001 to 005 appear in chronological order with their official links

#### Scenario: Unknown dossier
- **WHEN** a reader opens a dossier that is not imported
- **THEN** the response is 404 with a plain message and no stack trace

### Requirement: No unsupported inference
The page SHALL label authors as listed authors of a document and SHALL NOT display words such as "supports", "opposes" or "influence". It SHALL state that votes and text comparison are not yet part of this view.

#### Scenario: Sponsor display
- **WHEN** an amendment lists an author
- **THEN** the author is shown as "listed author" with no voting stance

### Requirement: Safe rendering
All imported text SHALL be escaped on output, and external links SHALL point only to allowlisted official hosts.

#### Scenario: Hostile title
- **WHEN** an imported title contains HTML markup
- **THEN** the markup is displayed as text, not interpreted

### Requirement: Index and calendar
The system SHALL list imported dossiers on the start page and SHALL show, on a dossier's overview, the procedure calendar lines as printed with their dates.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** every imported dossier is listed with a link to its overview

### Requirement: Honest provenance wording
The overview SHALL say whether the source was fetched by the application or supplied as a copy by an editor, and on which date it was taken from the official site.

#### Scenario: Editor-supplied copy
- **WHEN** the dossier page was imported from a local file
- **THEN** the overview says it is a copy supplied by an editor and gives the manifest's retrieval date

### Requirement: The list of dossiers is filtered and paged
The start page SHALL list dossiers newest first (by legislature, then by number as a number), fifty to a page, and SHALL filter by words of the title, by dossier number, by a whole dossier code including its legislature, by legislature, and by whether at least two text versions exist. It SHALL mark dossiers that have at least two text versions, whether an editor declared them or software found them, and say how many dossiers match.

#### Scenario: Code of another legislature
- **WHEN** the query is the code of a dossier that is not stored
- **THEN** no dossier matches, even if the same number exists in another legislature

#### Scenario: Out-of-range page or malformed parameter
- **WHEN** the page or legislature parameter is not a usable number
- **THEN** the page answers normally with the nearest page or without that filter

#### Scenario: One version only
- **WHEN** only one version of a dossier's text was found
- **THEN** the dossier is not marked as compared

### Requirement: Bills and search lead to members
On a dossier's page an author printed with a member key SHALL link to that member's page; an author without one SHALL be plain text. When the query on the start page matches printed names of members, the page SHALL name up to five of them with links and link to the full list of matches.

#### Scenario: Query is a member's family name
- **WHEN** the reader searches the start page for a member's family name
- **THEN** the member is named above the list of dossiers, whether or not any title matches

### Requirement: A re-parse is not presented as a reading of the site
When the last run of a dossier parsed its stored copy again and read nothing from the site, the overview SHALL say that the stored copy was read again on that date, beside the unchanged date on which the copy was taken from the official site. It SHALL NOT present that date as a reading of the site. It SHALL still give the date of the last run that did read the site for that dossier, and SHALL give no such date when no run that read the site is recorded.

#### Scenario: Dossier corrected by a re-parse
- **WHEN** a dossier's page was fetched on one day and its stored copy parsed again on a later day
- **THEN** the overview gives the first day as the retrieval date and says the stored copy was read again on the later day

#### Scenario: Unchanged page read again from the site, then re-parsed
- **WHEN** a dossier's page was fetched on 4 January, read again from the site with unchanged content on 20 January, and its stored copy parsed again on 21 January
- **THEN** the overview gives 4 January as the retrieval date, 20 January as the last reading and 21 January as the day the stored copy was read again

### Requirement: A submission date printed without a label is shown as such
When the dossier page prints the submission date in a row without a label, the overview and the timeline SHALL say beside that date that the page prints it without a label, and the overview SHALL say what the reading rests on (it equals the filing date printed for the main document). The dossier's JSON SHALL state whether the label was printed. A submission date printed with its label SHALL carry no such note.

#### Scenario: Report dossier without a label on its date
- **WHEN** a reader opens the overview of a dossier whose page prints "09/06/2024" in a header row without a label
- **THEN** the page shows "Submitted 9 June 2024" followed by a note that the date is printed without a label and equals the main document's filing date

#### Scenario: Labelled date
- **WHEN** a reader opens the overview of a dossier whose page prints "Indieningsdatum 05/10/2023"
- **THEN** the date is shown without a note, and the JSON says the label was printed

### Requirement: The list of dossiers filters by what the dossier page prints
The start page SHALL also filter by the status printed on the dossier page (the exact list of labels, or none printed), by the type label printed for the main document, and by which milestone dates are present (submission, Chamber vote, law, Gazette publication). It SHALL say which of these filters is applied and keep them across pages.

#### Scenario: Status and type
- **WHEN** a reader opens the list for status HANGEND KAMER and type WETSVOORSTEL - KAMER
- **THEN** only dossiers printed with exactly that status and that main-document type are listed, and the page says so

#### Scenario: No status printed
- **WHEN** a reader opens the list for dossiers without a printed status
- **THEN** only dossiers whose page prints no status are listed

### Requirement: Filter values the list cannot apply
The start page SHALL refuse as a bad request a milestone it does not know, an oversized status or type value, and more status labels than a dossier page prints. A status or a type that no stored dossier prints SHALL NOT be refused: the page SHALL answer with an empty list and say that no dossier matches.

#### Scenario: Unknown milestone
- **WHEN** the address asks for a milestone the page does not know
- **THEN** the request is refused as a bad request

#### Scenario: Status that no page prints
- **WHEN** the address asks for a status or a type that no stored dossier prints
- **THEN** the page answers normally and no dossier is listed

### Requirement: The start page leads to the overview of a legislature
The start page SHALL link to the overview of every legislature that holds dossiers.

#### Scenario: One legislature stored
- **WHEN** dossiers of legislature 56 are stored
- **THEN** the start page links to the overview of legislature 56

### Requirement: The dossier's pages show its change counts
The overview of a dossier and its comparison page SHALL show the stored paragraph counts of its earliest and latest version when the dossier has at least two versions, and SHALL say so when no count is stored.

#### Scenario: Counts not stored yet
- **WHEN** a dossier has two versions and the counting command has not run
- **THEN** both pages say that the paragraphs have not been counted yet

### Requirement: The site leads to the search and the topics
The header of every page SHALL link to the search and to the topics. The start page SHALL offer the search of titles and texts as its own form, and SHALL keep the filter of its list by words of the title or a dossier number.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** a form sends a query to the search page, and the list can still be filtered by title words

### Requirement: The dossier overview shows the printed descriptors
The overview of a dossier SHALL show the Eurovoc main descriptor, the descriptors and the free keywords exactly as the dossier page prints them, when it prints them, and SHALL link the main descriptor to its topic page.

#### Scenario: Dossier with a main descriptor
- **WHEN** the dossier page prints a main descriptor
- **THEN** the overview shows it as a link to the topic page of that descriptor

### Requirement: The overview says when the page was last compared and what changed
When the scheduled refresh compared a dossier's page with the official site after the stored copy was taken, the overview SHALL give the date of that comparison and say that the page was found unchanged. The overview SHALL list the dossier's most recent recorded changes, newest first, with a link to all of them, and SHALL show nothing of the kind for a dossier without recorded changes.

#### Scenario: Unchanged at the last comparison
- **WHEN** a dossier's stored copy was taken on one day and the refresh found the page unchanged on a later day
- **THEN** the overview gives the first day as the retrieval date and says the page was compared with the official site and found unchanged on the later day

#### Scenario: Dossier with recorded changes
- **WHEN** a change of status was recorded for a dossier
- **THEN** its overview shows that change under "Recent changes" with the status before and after

#### Scenario: Dossier without recorded changes
- **WHEN** no change was recorded for a dossier
- **THEN** its overview has no "Recent changes" block

### Requirement: The dossier overview says what the other program methods found
The dossier overview SHALL show, under the counts of changed paragraphs, the same line as the comparison page about where each version located by software starts and ends, with the same wording and link. A dossier without a version located by software shows no such line.

#### Scenario: Dossier with versions found by software
- **WHEN** the overview of a dossier whose versions were found by software is opened after the cross-checks were made
- **THEN** it shows per version document what the program methods say and links to their answers side by side

#### Scenario: Dossier kept in a case file
- **WHEN** the versions of a dossier were declared by an editor
- **THEN** no line is shown

### Requirement: The About page
The site SHALL have a page `/about/`, linked in the footer of every page for readers. It SHALL say once that this is a trial version, no official site of the Chamber, limited to the current term, with texts read by software that contain errors, and that the official PDF is to be checked before quoting. No other page, file, feed or data answer SHALL say that this is a trial version.

#### Scenario: The page is opened
- **WHEN** a reader follows "About" in the footer
- **THEN** the notice stands there once, with the links to the corrections and the error report

#### Scenario: Any other address
- **WHEN** another page, a CSV file, a feed, an XML document or a JSON answer is asked for
- **THEN** nothing the site itself writes there contains the word "trial"

### Requirement: What the About page tells beside the notice
The page SHALL say what the site does and where its data comes from, and link to the corrections and the error report. It SHALL show `SITE_CONTACT` when that is set and otherwise name nobody.

#### Scenario: No contact is set
- **WHEN** `SITE_CONTACT` is empty
- **THEN** the page has no line about who is responsible and says that reporting an error is not open yet

### Requirement: An unknown address gets a page of the site
An address that leads to no page SHALL be answered with status 404 and a page of the site that links to the dossiers and the search.

#### Scenario: Unknown dossier
- **WHEN** the address of a dossier the site does not hold is opened
- **THEN** the answer has status 404 and links to the dossiers and the search

### Requirement: The start page opens with the comparison
The first page of the unfiltered list SHALL open with a heading and a sentence that say the site shows how a bill changed. It SHALL link to the list of all dossiers with a comparison when one is stored, and to the overview of the newest legislature with counted changes, ordered by changed paragraphs, when there are such counts. The list of dossiers SHALL follow under its own heading. A filtered list and every later page SHALL have no opening.

#### Scenario: First visit
- **WHEN** a reader opens the start page without a filter
- **THEN** it opens with the heading about how a bill changed, and the list of dossiers follows

#### Scenario: Filtered list or later page
- **WHEN** the reader filters the list or opens its second page
- **THEN** the page is headed “Dossiers” and shows no examples

### Requirement: Example bills on the start page
The opening of the start page SHALL show up to three example bills of the Chamber, each with one fact and a link to the comparison of the two versions that show it. It SHALL NOT say who made the change or why. An example SHALL be shown only when both versions are stored.

#### Scenario: Example stored with a comparison
- **WHEN** both versions named by an example are stored
- **THEN** the example leads to the comparison of those two versions, also after a later version is stored

#### Scenario: Example not stored
- **WHEN** the dossier of an example is not stored, or one of its two versions is not
- **THEN** that example is not shown and the page answers normally

### Requirement: The name of the site
Every page for readers, the page for an unknown address included, SHALL name the site "Belgian Law Diff" in its header and its title, and the header SHALL say that it shows bills of the federal Chamber. Feeds and references SHALL use the same name. No page, feed or data answer SHALL use the earlier name "Parliament Git"; identifiers that other software reads (the XML namespace, the release format) keep their value.

#### Scenario: A reader opens any page
- **WHEN** a page for readers is opened, or an address the site does not know
- **THEN** its header and its title carry "Belgian Law Diff"

#### Scenario: A reader copies a reference
- **WHEN** a reference to a paragraph, a change or a vote is copied
- **THEN** it names "Belgian Law Diff" and its key begins with `belgianlawdiff-`

### Requirement: Pages fit a narrow screen
A page SHALL NOT be wider than the screen at 320 CSS pixels, except that a table that needs more room SHALL scroll in a box of its own. Such a box SHALL have a name, SHALL be reachable with the keyboard and SHALL show at its edge that columns are hidden. The table of change counts SHALL fit without such a box.

#### Scenario: Comparison on a phone
- **WHEN** a reader opens a comparison on a screen 320 pixels wide
- **THEN** the change counts of both languages and the lists that choose the versions are wholly on the screen

#### Scenario: A wide table on a phone
- **WHEN** the table of members is wider than the screen
- **THEN** the table scrolls in its box and the rest of the page does not move sideways

#### Scenario: A language that was not counted
- **WHEN** the counts of one language were not made
- **THEN** the column of that language gives the reason once, beside the counts of the other language

### Requirement: The header can be skipped
Every page SHALL start with a link to its main content, visible when it has the focus. A comparison SHALL also have one to the compared text.

#### Scenario: Keyboard
- **WHEN** the reader presses Tab on a page just opened and follows the first link
- **THEN** the next Tab reaches the first control of the main content

### Requirement: Removed and added words stand apart
Where an addition follows a removal directly, a gap SHALL separate them, and both SHALL stay marked by more than colour. Tick boxes and radio buttons SHALL be at least 24 CSS pixels wide and high.

#### Scenario: A replaced word
- **WHEN** "het" is replaced by "zijn"
- **THEN** the two words do not read as one

### Requirement: The compared text comes before its explanations
A comparison SHALL show the title of the bill, the choice of versions and the warnings, then the compared text, then the explanations under the heading "About this comparison". The statement that software found the versions and no editor has checked them, a passage that could not be read and the line on the program methods, unless they agree on every version, SHALL stand above the text and be visible without opening anything. Long explanations MAY be folded.

#### Scenario: Methods disagree
- **WHEN** the program methods disagree on where a version starts or ends
- **THEN** the line that says so stands above the text, unfolded

#### Scenario: No other method confirms a version
- **WHEN** no other program method answers for a version, or the check is older than the version
- **THEN** the line stands above the text as well

#### Scenario: Methods agree
- **WHEN** the methods agree on every version
- **THEN** the line stands under "About this comparison"

### Requirement: Every view of a dossier is headed by the title of the bill
The overview, timeline, amendments, votes, discussion, comparison and single-change pages of a dossier SHALL have the title of the bill as their main heading, marked as Dutch. The pages of a release SHALL use the title the release froze.

#### Scenario: Shared link
- **WHEN** a reader opens a link to the votes of a dossier
- **THEN** the main heading is the title of that bill, and "Decisions in plenary" heads the view

### Requirement: The search and the filter of the start page are told apart
The search of titles and texts SHALL stand under its own heading. The filter SHALL stand between the heading of the list and the list.

#### Scenario: Start page
- **WHEN** a reader opens the start page
- **THEN** the search comes before the heading "Dossiers" and the filter after it

### Requirement: The Chamber's words look different from the site's
Text printed by the Chamber (the title of a bill where it heads a page or stands in the list of dossiers, the compared text, stored documents, proposed wording and quoted passages) SHALL stand in a serif typeface and what the site says about it in a sans-serif one. Both SHALL come from the reader's own device: no font SHALL be loaded. The difference SHALL NOT replace any label that says who wrote or read a text.

#### Scenario: Comparison
- **WHEN** a reader opens a comparison
- **THEN** the paragraphs of the bill are in the serif typeface, and the labels "changed", "added" and "removed" and the explanations are not

### Requirement: The status the Chamber prints stands first
The overview of a dossier SHALL show, before the dates, every status label its page prints, as printed, with the day the page was read, and the meaning in English where the words are known. A page that prints no status SHALL be said to print none.

#### Scenario: A withdrawn bill
- **WHEN** the Chamber's page prints "INGETROKKEN KAMER"
- **THEN** the overview shows that label and "withdrawn, Chamber" above the dates

### Requirement: The day the data was read
The start page, the About page, the overview of a legislature and the downloads page SHALL give the first and the last day on which the stored dossier pages were last read from the Chamber's site, computed from the stored readings, and SHALL say that later publications may be missing.

#### Scenario: All pages read on one day
- **WHEN** every stored dossier page was read on 24 December 2026
- **THEN** these pages name that one day

### Requirement: A law dated after its publication is marked
Where the Chamber prints a law date later than the publication date, the dossier overview and the timeline SHALL show both as printed and SHALL say that one of them is wrong in the source.

#### Scenario: Law dated 2028, published 2026
- **WHEN** the page prints 31 July 2028 as the date of the law and 22 July 2026 as the date of publication
- **THEN** the law date stands with the note
