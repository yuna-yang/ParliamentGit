# change-feeds Specification

## Purpose
Let a reader follow the changes this site records, for the whole site, one dossier or one topic, from a feed reader: valid Atom 1.0, built from the stored change records only, cheap to poll, and needing no account or e-mail address.

## Requirements

### Requirement: Feeds of recorded changes
The site SHALL offer, by GET and HEAD only, an Atom 1.0 feed of the recorded changes at `/changes/feed/` (every change), at `/d/<code>/feed/` (one dossier) and at `/topics/<descriptor>/feed/` (the dossiers whose page prints that Eurovoc main descriptor, compared exactly as printed). Each feed SHALL list the newest changes first and at most 100 of them. The site feed SHALL accept the parameter `kind` with the same values as the page of recent changes. An unknown dossier and a descriptor that no stored dossier prints SHALL be answered as not found; an unknown parameter, a parameter given twice and an unknown kind SHALL be refused as a bad request. There SHALL be no feed per member. As the other read-only data, a feed SHALL be readable from any origin.

#### Scenario: Site feed
- **WHEN** 120 changes are recorded and the site feed is requested
- **THEN** the answer is a well-formed Atom document with the 100 newest changes, newest first

#### Scenario: One kind
- **WHEN** the site feed is requested with the kind "status changed"
- **THEN** only status changes are entries, and the feed's own address in the document carries that kind

#### Scenario: Dossier feed
- **WHEN** the feed of a dossier is requested
- **THEN** its entries are the changes of that dossier and of no other

#### Scenario: Topic feed
- **WHEN** the feed of a descriptor printed on two dossiers is requested
- **THEN** its entries are the changes of those two dossiers and of no other

#### Scenario: Unknown dossier or descriptor
- **WHEN** the address names a dossier that is not stored or a descriptor no dossier prints
- **THEN** the answer is "not found"

#### Scenario: Unknown parameter
- **WHEN** a feed is requested with a parameter it does not take, or the site feed with a kind that does not exist
- **THEN** the answer is "bad request" with an explanation

#### Scenario: A descriptor that ends in "/feed"
- **WHEN** a dossier prints a main descriptor that ends in "/feed", no dossier prints the descriptor without that ending, and the address of that descriptor's page is requested, with or without the page's own parameters
- **THEN** the answer is the topic page of that descriptor, not a feed and not "bad request"

### Requirement: An entry can be read without opening it
Each entry SHALL have a title that names the dossier and what changed, with the values exactly as the source printed them; a summary that gives the value before and after, the dossier title as printed, the time the change was detected with the statement that this is when this site noticed it and not when it happened at the Chamber (and, where the page prints a date for the thing that changed, that printed date); a link to the dossier's page on this site; and the official address of the stored copy that shows the change when that address is on an approved official host. A version found by software SHALL carry, in the title and in the summary, the statement that no editor checked it. Nothing SHALL be stated that the change record does not hold. Every value SHALL be escaped so that text printed by the source cannot become markup in the document or in a reader that shows the summary.

#### Scenario: Status change
- **WHEN** the status of dossier 56K1 changed from "HANGEND KAMER" to "AANGENOMEN KAMER"
- **THEN** the entry's title is "56K1: status changed from HANGEND KAMER to AANGENOMEN KAMER" and its summary gives both values, the dossier title, and the time of detection with the statement about what that time is

#### Scenario: Version found by software
- **WHEN** an entry reports a version found by software
- **THEN** its title and its summary say that it was found by software and not checked by an editor

#### Scenario: Markup in a printed value
- **WHEN** a dossier title holds `<script>` and `&`
- **THEN** the document is well formed and a reader that renders the summary as HTML shows those characters as text

### Requirement: A stored character that XML does not allow cannot break a feed
A character that XML 1.0 does not allow (a control character other than tab, line feed and carriage return; U+FFFE; U+FFFF; a lone surrogate) in any stored value a feed words or links SHALL be replaced in the document by U+FFFD. The feed SHALL be answered and SHALL be well formed, and the stored value SHALL stay as it is.

#### Scenario: Control character in a title and in a value
- **WHEN** a dossier title holds U+001B and the value of a recorded change holds U+0002 or U+FFFE
- **THEN** the site feed, the feed of that dossier and the feed of its topic are answered as well-formed documents in which U+FFFD stands in place of each such character, and the stored title and value are unchanged

### Requirement: Entry identity is stable
The id of an entry SHALL be built from the site address and the key of the change record, SHALL be unique within a feed and SHALL be the same in every feed and every answer that carries that change. `updated` and `published` of an entry SHALL be the time the change was detected.

#### Scenario: Two answers
- **WHEN** a feed is requested twice, and the same change appears in the site feed and in a dossier feed
- **THEN** the change has one id in all of them and no two entries of a feed share an id

### Requirement: The feed says what it covers
Each feed SHALL carry a title, an id, an author, its own address as the self link, a link to the page it belongs to, a time as `updated`, and a subtitle that says that changes are recorded only from the site's first refresh run onwards and only for what the refresh reads. The subtitle of a topic feed SHALL state how many of the stored dossiers print a main descriptor, as a count and a percentage computed when the feed is made. The rights statement SHALL say that official acts carry no copyright in Belgium and name the licence of the site's own compilation as configured. A feed with no change to list SHALL be a valid Atom document that says in its subtitle that nothing is recorded. The feed of a dossier the scheduled refresh does not follow (one an editor prepared) SHALL say so in its subtitle, with or without entries.

#### Scenario: Topic coverage
- **WHEN** 3 of 5 stored dossiers print a main descriptor and a topic feed is requested
- **THEN** its subtitle says that 3 of the 5 stored dossiers (60%) print one

#### Scenario: Dossier without a recorded change
- **WHEN** the feed of a dossier with no recorded change is requested
- **THEN** the answer is a valid Atom document without entries whose subtitle says that no change has been recorded for this dossier yet

#### Scenario: Licence
- **WHEN** the licence configured is CC BY 4.0
- **THEN** the rights statement of every feed names CC BY 4.0 and its address

#### Scenario: Dossier prepared by an editor after changes were recorded
- **WHEN** changes were recorded for a dossier and an editor prepared it afterwards
- **THEN** its feed still lists those changes and its subtitle says that the scheduled refresh does not follow it and no new change is recorded for it

### Requirement: The time of a feed is a stored time
`updated` of a feed SHALL be the time its newest entry was detected. A feed without entries SHALL carry the end of the last refresh run that ended; before any run, the time of the newest stored copy of a source. Two answers of an unchanged feed SHALL therefore be the same document. Only where nothing at all is stored SHALL `updated` be the time of the answer.

#### Scenario: Before the first refresh run
- **WHEN** no change is recorded, no refresh run has ended, and a feed is requested twice
- **THEN** both answers carry the time of the newest stored copy as `updated` and are the same document

### Requirement: Absolute addresses come from configuration
Every absolute address in a feed (the feed's own address, links, ids) and every feed address shown on a page SHALL be built from the configured site address and SHALL NOT be taken from the `Host` header of the request. Where no site address is configured, the address of the request SHALL be used only when debug mode is on; otherwise the feeds SHALL be answered as not found and the pages SHALL show no feed link.

#### Scenario: Request under another host name
- **WHEN** the site address is configured and a feed is requested under another host name the server accepts
- **THEN** every address in the document carries the configured site address

#### Scenario: No site address, debug off
- **WHEN** no site address is configured and debug mode is off
- **THEN** a feed is answered as not found and the pages show no feed link

### Requirement: Polling costs little
Every feed answer SHALL carry an `ETag` and `Cache-Control` with a `max-age`. It SHALL carry the feed's time as `Last-Modified` only when that time is a stored time at least one minute old: `Last-Modified` counts whole seconds, and a change recorded in the same second as the newest one could not be told from it. A request whose `If-None-Match` names the current `ETag`, or that has no `If-None-Match` and whose `If-Modified-Since` is not older than a `Last-Modified` the answer would carry, SHALL be answered `304 Not Modified` without the document. The `ETag` SHALL change when an entry, the title, the subtitle or the rights statement of the feed changes.

#### Scenario: Nothing new
- **WHEN** a reader sends the `ETag` it received and no change was recorded since
- **THEN** the answer is 304 with no body

#### Scenario: A new change
- **WHEN** a change is recorded after the reader's last request
- **THEN** the `ETag` differs and the answer is 200 with the new entry

#### Scenario: Two changes within one second
- **WHEN** a feed is requested a moment after a change was recorded, and a second change is recorded within the same second
- **THEN** the first answer carries no `Last-Modified`, and a reader that sends only `If-Modified-Since` with the time of that second is answered 200 with both changes

#### Scenario: Nothing stored
- **WHEN** the database holds no change, no refresh run and no stored copy
- **THEN** the site feed is a valid document without `Last-Modified`, and a reader that sends its `ETag` is answered 304

### Requirement: Pages advertise their feed
The page of recent changes, the overview of a dossier and the page of a topic SHALL each show a "Follow" link to their feed and SHALL name it in the head of the page as an alternate of type `application/atom+xml`. On the page of recent changes a kind that is selected SHALL be carried to the feed, and a dossier that is selected SHALL lead to that dossier's feed. For a dossier the scheduled refresh does not follow (one an editor prepared), the overview and the page of recent changes of that dossier SHALL show neither the link nor the alternate and SHALL say instead that no new change is recorded for it and that it is not offered as a feed. The page of recent changes SHALL explain in a short text what a feed is and that no account and no e-mail address is needed. Each row of a list of changes SHALL carry an anchor named after the change record.

#### Scenario: Dossier overview
- **WHEN** a reader opens the overview of a dossier on a site with a configured address
- **THEN** the page shows a link to that dossier's feed and names it in its head

#### Scenario: Dossier prepared by an editor
- **WHEN** a reader opens the overview of a dossier an editor prepared
- **THEN** the page shows no "Follow" link and no alternate in its head, and says that the scheduled refresh does not follow such a dossier and that it is not offered as a feed

#### Scenario: Help text
- **WHEN** a reader opens the page of recent changes
- **THEN** it says what a feed is and that following needs no account and no e-mail address
