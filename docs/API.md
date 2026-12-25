# Read-only data: JSON lists, CSV files, feeds, stable addresses

Everything here answers GET only (anything else: 405; the feeds also answer HEAD), needs no key and sends
`Access-Control-Allow-Origin: *`.
A release never changes and is the form to cite; every other answer is the working copy, the current state, which may
change. The code: `releases/views.py` (dossier and release), `releases/lists.py` (paged lists),
`releases/datasets.py` and `releases/downloads.py` (CSV), `reader/citation.py` (references), `reader/feeds.py` (feeds).

**Licence.** The site's own compilation of the data (the JSON answers, the CSV files with their data dictionary, the
feeds, the releases) is offered under CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>, unless the running
site names another licence on `/downloads/`. The official documents themselves carry no copyright in Belgium and
remain the authority. `LICENSE-DATA.md` in the repository says what is covered and what is not; the code is not.

The examples were taken on 2026-12-25 from the local database through Django's test client, which is why the
addresses start with `http://localhost`. Where an answer is shortened, a line says so.

## Addresses that existed before (unchanged)

| Address | Answer |
|---|---|
| `/api/v1/` | Index of the endpoints |
| `/api/v1/dossiers/` | All dossiers in short form (code, title, working copy, latest release), not paged |
| `/api/v1/dossiers/<code>/` | The whole working copy of one dossier |
| `/api/v1/releases/` , `/api/v1/releases/<number>/` | The releases; one release with its digest and frozen content |

Since the change overview (work item 19) the working copy of a dossier, `/api/v1/dossiers/<code>/`, also has a list
`change_summary`: the stored counts of changed paragraphs between its first and last version, one entry per
language, empty until `build_change_summary` has run. Everything else in that answer is as before. The counts are
in no release, no paged list and no CSV file.

## Paged lists

Each list has one fixed order, stated in the answer. Parameters: `page` (from 1, default 1) and `page_size`
(default 50, **at most 200**). Follow `next` until it is `null` to read a whole list.

| Answer field | Meaning |
|---|---|
| `count`, `pages` | Entries in the whole list; pages at this page size |
| `page`, `page_size`, `max_page_size` | What was served, and the largest page size allowed |
| `order` | The fixed order, in words |
| `next`, `previous` | Full address of the neighbouring page, or `null` |
| `results` | The entries of this page |

Refused, always as JSON of the form `{"error": "…"}`:

- 400 for a parameter that is unknown, given twice, not a whole number from 1, or a `page_size` above 200. Nothing is
  silently capped. Real answer to `?page_size=500`:
  `{"error": "page_size is at most 200; got 500. Ask for more entries by following 'next'."}`
- 404 for a page past the end, an unknown dossier, or a legislature of which nothing is stored. Real answers:
  to `?page=9999`, `{"error": "This list has 40 pages of 50; page 9999 does not exist."}`; to
  `/api/v1/dossiers/56K9999/documents/`, `{"error": "This dossier has not been imported."}`; to
  `/api/v1/legislatures/99/dossiers/`, `{"error": "No dossier of legislature 99 is stored."}`

(The addresses that existed before answer an unknown dossier or release with a plain "not found" page, as they always did.)

An entry has the same fields, made by the same code, as the matching part of `/api/v1/dossiers/<code>/`, plus the
source it was read from where the whole-dossier answer keeps that elsewhere.

### Dossiers of a legislature: `/api/v1/legislatures/<number>/dossiers/`

Order: chamber, then dossier number as a number. `GET /api/v1/legislatures/56/dossiers/?page=2&page_size=1`:

```json
{
 "count": 1961,
 "page": 2,
 "pages": 1961,
 "page_size": 1,
 "max_page_size": 200,
 "order": "chamber, then dossier number, ascending",
 "next": "http://localhost/api/v1/legislatures/56/dossiers/?page=3&page_size=1",
 "previous": "http://localhost/api/v1/legislatures/56/dossiers/?page=1&page_size=1",
 "results": [
  {
   "code": "56K2",
   "jurisdiction": "BE",
   "chamber": "K",
   "legislature": 56,
   "number": "2",
   "title": "Taalgroepen.",
   "submitted_on": "2024-07-22",
   "submitted_on_label_printed": false,
   "chamber_vote_on": null,
   "senate_vote_on": null,
   "law_dated_on": null,
   "gazette_published_on": null,
   "status_labels": [],
   "source": {
    "url": "https://www.dekamer.be/flwb/html/56/N/56K0002.html",
    "kind": "dossier-fiche",
    "sha256": "236b615b375b2ad4e10f9613bc58c3f956e79c07b580244f214f16513516127b",
    "content_sha256": "332da34fb2cc48c0a68066380bebf02e9f54a219b13362184b27f30d7aab645a",
    "retrieved_at": "2026-12-24T14:03:24.140302+00:00",
    "origin": "live"
   },
   "parser_versions": {
    "dossier-fiche": "fiche-nl-0.6"
   },
   "latest_release": null,
   "links": {
    "working_copy": "/api/v1/dossiers/56K2/",
    "documents": "/api/v1/dossiers/56K2/documents/",
    "text_versions": "/api/v1/dossiers/56K2/text-versions/",
    "roll_calls": "/api/v1/dossiers/56K2/roll-calls/",
    "page": "/d/56K2/"
   }
  }
 ]
}
```

`source.origin`: `live` = fetched by this application from the official site; `offline` = a copy an editor supplied
with the time it was taken. `sha256` is the digest of the bytes as received.

### Documents of a dossier: `/api/v1/dossiers/<code>/documents/`

Order: Chamber documents before the Senate documents the page lists, then document number, then the printed code
(a dossier page can list several Senate documents under one number: 56K568 lists eleven numbered 001). `listed_in` is the dossier
page that states the type, dates and authors; `text.source` is the PDF the stored text was read from (`text` is
`null` when no text is stored). `GET /api/v1/dossiers/55K3719/documents/?page_size=1`, the entry in `results`:

```json
{
 "code": "55K3719001",
 "body": "K",
 "number": "001",
 "is_main": true,
 "type_label": "OVERGEZONDEN ONTWERP",
 "filed_on": "2023-11-24",
 "distributed_on": "2023-11-28",
 "pdf_url": "https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf",
 "notes": [],
 "authors": [
  {"printed": "Sénat/Senaat (AUTEUR)", "name": "Sénat/Senaat", "party": "", "role": "AUTEUR"}
 ],
 "text": {
  "pages": 3,
  "extractor": "pdftext-0.1",
  "source": {
   "url": "https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf",
   "kind": "pdf",
   "sha256": "f129e646644e2cf1b19e8e386f4873a37539b19b1c0156ceee06fc47e05b69f9",
   "content_sha256": "f129e646644e2cf1b19e8e386f4873a37539b19b1c0156ceee06fc47e05b69f9",
   "retrieved_at": "2026-12-24T02:10:00+00:00",
   "origin": "offline"
  },
  "xml_sha256": "5076e57106ed504f0bef87d039e22d8c805176ef1760539eae7d71356c7915bb",
  "references": []
 },
 "listed_in": {
  "url": "https://www.dekamer.be/flwb/html/55/N/55K3719.html",
  "kind": "dossier-fiche",
  "sha256": "951dcb4331317dfe412ba318d80f2d4bd9fa4bf89d30521bcf0c0dbda1c934d8",
  "content_sha256": "ebc2ed36ffbff3aaf4251c4298679ade3cd644d7d303e3ede58d014e36804f9c",
  "retrieved_at": "2026-12-24T01:40:05+00:00",
  "origin": "offline"
 }
}
```

(The envelope around it said `"count": 6, "pages": 6, "next": "http://localhost/api/v1/dossiers/55K3719/documents/?page=2&page_size=1"`.)

### Text versions of a dossier: `/api/v1/dossiers/<code>/text-versions/`

Order: the order of the versions in the procedure. `origin` is `editor` for a version an editor declared in a case
file and `detected` for one found by software and checked by no one (then `finder` names the finder's version).
`text` holds every paragraph of the version per language. `GET /api/v1/dossiers/55K3719/text-versions/?page_size=1`,
the entry in `results` (the French and German paragraphs are left out here; the answer has them in the same form):

```json
{
 "key": "transmitted",
 "label": "Draft transmitted by the Senate (document 001)",
 "document": "001",
 "from_anchor": "p3-1",
 "to_anchor": "p3-9",
 "same_as": null,
 "evidence_anchor": "",
 "note": "",
 "origin": "editor",
 "finder": "",
 "text": {
  "nl": [
   {"anchor": "p3-2", "text": "Enig artikel"},
   {"anchor": "p3-5", "text": "Artikel 7bis van de Grondwet wordt aangevuld met een lid, luidende:"},
   {"anchor": "p3-8", "text": "“Bij de uitoefening van hun respectieve bevoegdheden streven de federale Staat, de gemeenschappen en de gewesten naar bescherming van en zorg voor dieren als wezens met gevoel.”"}
  ]
 },
 "source": {
  "url": "https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf",
  "kind": "pdf",
  "sha256": "f129e646644e2cf1b19e8e386f4873a37539b19b1c0156ceee06fc47e05b69f9",
  "content_sha256": "f129e646644e2cf1b19e8e386f4873a37539b19b1c0156ceee06fc47e05b69f9",
  "retrieved_at": "2026-12-24T02:10:00+00:00",
  "origin": "offline"
 }
}
```

### Roll calls of a dossier, with every ballot: `/api/v1/dossiers/<code>/roll-calls/`

Order: date of the sitting, sitting number, vote number. `names` lists every member as printed under the vote;
`decisions` are the questions of this dossier the vote decided, with the report's own sentences and, where an editor
made one, the link to an amendment. A ballot says how a member voted, not why.
`GET /api/v1/dossiers/55K3469/roll-calls/?page_size=1`, the entry in `results` (122 of the 126 names and the
`decisions` list are left out here):

```json
{
 "sitting": 272,
 "held_on": "2023-11-23",
 "number": 14,
 "yes": 126,
 "no": 0,
 "abstain": 0,
 "body": {"yes": 126, "no": 0, "abstain": 0, "total": 126},
 "totals_agree": true,
 "annex_paragraph": 1732,
 "names": {
  "yes": ["Anseeuw Björn", "Aouasti Khalil", "Arens Josy", "Bacquelaine Daniel"],
  "no": [],
  "abstain": []
 },
 "source": {
  "url": "https://www.dekamer.be/doc/PCRI/html/55/ip272x.html",
  "kind": "plenary-report",
  "sha256": "adfb2768b4fc25ee009d8a5fb5c144b32f87e89195845f500d4d099fa6a12dd7"
 }
}
```

(`source` also has `content_sha256`, `retrieved_at` and `origin`, as in the examples above.)

### Members as printed: `/api/v1/legislatures/<number>/members/`

Members as the dossier pages of that legislature print them on author lines, by the Chamber's own member key. The
list gives no figure about a person; what a member signed is on the member's page and in each dossier's documents.
Order: the key. `GET /api/v1/legislatures/56/members/?page_size=2`:

```json
{
 "count": 150,
 "page": 1,
 "pages": 75,
 "page_size": 2,
 "max_page_size": 200,
 "order": "the Chamber's member key, ascending",
 "next": "http://localhost/api/v1/legislatures/56/members/?page=2&page_size=2",
 "previous": null,
 "results": [
  {
   "key": "00636",
   "name": "Marijke Dillen",
   "other_names": [],
   "parties_printed": ["VB"],
   "page": "/m/00636/",
   "chamber_profile": "https://www.dekamer.be/kvvcr/showpage.cfm?section=/depute&language=nl&cfm=cvview.cfm?key=00636"
  },
  {
   "key": "00757",
   "name": "Daniel Bacquelaine",
   "other_names": [],
   "parties_printed": ["MR"],
   "page": "/m/00757/",
   "chamber_profile": "https://www.dekamer.be/kvvcr/showpage.cfm?section=/depute&language=nl&cfm=cvview.cfm?key=00757"
  }
 ]
}
```

## CSV files

The page `/downloads/` lists the files, the terms of reuse and the data dictionary (every column with its meaning).
The dictionary and the files come from one definition, `releases/datasets.py`, so that page is the reference for
the columns.

| File | One row is |
|---|---|
| `/downloads/dossiers.csv` | a dossier |
| `/downloads/documents.csv` | a document listed on a dossier page |
| `/downloads/text_versions.csv` | a version of a bill's text located in the stored documents |
| `/downloads/roll_calls.csv` | a question of a dossier decided by a roll call |
| `/downloads/ballots.csv` | a name printed under a roll call |
| `/downloads/paragraphs.csv?dossier=<code>` | a block of stored text, for one dossier |

- UTF-8 without a byte-order mark, a header row, dates as `YYYY-MM-DD`, times in UTC, `true`/`false`. An empty cell
  means the source does not state it.
- Every row has `source_url`, `source_sha256` and `source_retrieved_at` (the official address and the stored copy
  the row was read from) and `origin`: `software` = read or found by software and checked by no editor; `editor` =
  entered by an editor. What an editor added to a software-read row is in columns named `editor_…`.
- A text cell that starts with `=`, `+`, `-`, `@`, a tab or a carriage return is written with a leading apostrophe,
  so that a spreadsheet does not run it as a formula. Legal text often starts a list item with a dash: strip the
  apostrophe when reading with a program, or take the text from the JSON, which gives it untouched.
- A file takes no parameter except `dossier` on the paragraphs file; anything else is refused with 400, and so is a
  `dossier` value that is not exactly a dossier code. The paragraphs of the whole collection are not offered as one
  file (1,164,686 rows and 411 MB on 2026-12-25).
- The files are produced when asked for and are not paged: they are streamed row by row, without a length in the
  answer's headers. A transfer that breaks off is reported as failed by the program that fetches it (the answer is
  sent in chunks and the closing chunk is then missing); a file is complete only when the transfer ended normally.
  The number of rows of each whole-table file is shown on `/downloads/`.

Real first lines of `/downloads/ballots.csv`:

```text
legislature,sitting,held_on,vote,name_printed,choice,origin,source_url,source_sha256,source_retrieved_at
55,272,2023-11-23,14,Anseeuw Björn,yes,software,https://www.dekamer.be/doc/PCRI/html/55/ip272x.html,adfb2768b4fc25ee009d8a5fb5c144b32f87e89195845f500d4d099fa6a12dd7,2026-12-24T11:35:26+00:00
```

Real lines of `/downloads/text_versions.csv`, one declared by an editor and one found by software:

```text
dossier,key,position,label,document,from_anchor,to_anchor,same_as,evidence_anchor,text_in_document,note,origin,finder_version,source_url,source_sha256,source_retrieved_at
55K3469,bill,0,Bill as introduced by the government (document 001),55K3469001,p29-17,p35-10,,,55K3469001,,editor,,https://www.dekamer.be/FLWB/PDF/55/3469/55K3469001.pdf,db75356577319012e6f25e10a873b6be45ec4d9c7f08bff18500eca43fd6793b,2026-12-24T11:34:49+00:00
56K129,d001,0,Text as introduced (document 001),56K0129001,p9-5,p12-2,,,56K0129001,,software,stagefinder-0.2,https://www.dekamer.be/FLWB/PDF/56/0129/56K0129001.pdf,4e1d4cc2cfa76f19eae7f28c4dfd208d190a78abe4931748afb9c768ccbef144,2026-12-24T18:49:08.734091+00:00
```

## Feeds of recorded changes

Atom 1.0 (`application/atom+xml`), made from the changes the scheduled refresh records (`/changes/` shows the same
rows as a page). No account, no key, no e-mail address.

| Address | Entries |
|---|---|
| `/changes/feed/` | every recorded change |
| `/changes/feed/?kind=<kind>` | one kind: `dossier-new`, `document-listed`, `status-changed`, `milestone-added`, `calendar-added`, `text-stored`, `version-found`, `version-changed`, `other` |
| `/d/<code>/feed/` | the changes of one dossier |
| `/topics/<descriptor>/feed/` | the changes of the dossiers whose page prints that Eurovoc main descriptor, exactly as printed (percent-encoded in the address) |

- Newest first, at most 100 entries; older changes are on `/changes/`. There is no feed per member.
- What is recorded: a dossier read for the first time, a document newly listed, the status, the dates and the calendar
  lines as the Chamber's page prints them, a text stored by this site and a version located in it by software. Changes
  are recorded only from the site's first refresh run onwards. Dossiers prepared by an editor, the content of
  amendments and the votes are not followed. A topic feed covers only the dossiers that print a main descriptor;
  its subtitle gives the share (738 of 1,963 stored dossiers, 38%, on 2026-12-25).
- A dossier that an editor prepared is not read again by the refresh. Its feed address answers (with the changes
  recorded before the editor prepared it, if any) and says so in the subtitle; its pages show no "Follow" link and
  say why.
- An entry: `title` names the dossier and what changed with the values as printed; `summary` (HTML) gives the value
  before and after, the dossier title as printed, when the change was recorded, and the source; `link rel="alternate"`
  is the dossier's page on this site; `link rel="via"` is the official address of the stored copy that shows the
  change. `updated` and `published` are the time this site noticed the change, which can be days after the Chamber
  made it; a date the Chamber's page prints is in the summary. A version found by software says in the title and in
  the summary that no editor checked it.
- `id` of an entry is `<site address>/changes/#event-<number>`. It never changes for a change and is the same in
  every feed; opening it shows the list of recent changes, at the row when the row is on the first page.
- Every answer carries `ETag` and `Cache-Control: public, max-age=3600`. Send `If-None-Match` with the `ETag` of
  your last answer: when nothing changed the answer is `304` without a body. `Last-Modified` is the time of the
  feed (`updated`) and is sent only when that time is at least a minute old, because it counts whole seconds and
  could not tell two changes of one second apart; when you received one, `If-Modified-Since` works as well. In
  the minute after a change, and on a site that has stored nothing at all, only the `ETag` gives a `304`. A reader
  that sends only `If-Modified-Since` does not learn of a corrected dossier title until the feed's next change.
  Asking more often than once an hour brings nothing: the refresh runs once a night.
- `updated` of a feed is the time of its newest entry. A feed without entries carries the end of the last refresh
  run that ended and, before any run, the time the newest stored copy of a source was retrieved, so an unchanged
  feed is the same document every time it is asked.
- A character that XML 1.0 does not allow (a control character other than tab, line feed and carriage return;
  U+FFFE, U+FFFF) in a stored value is given as U+FFFD (the replacement character) in the feed; the stored value
  and the HTML pages keep it. No stored row holds one today (the HTML parser used for the Chamber's pages drops
  them), so this is a safeguard: without it one such value would make every feed that words it fail.
- The addresses inside a feed come from the site's configured address (`SITE_URL`). An unknown dossier or
  descriptor is 404; a parameter the feed does not take, or an unknown kind, is 400. On a site without a configured
  address the feeds are 404. The page of a descriptor that itself ends in `/feed` keeps its address; should
  dossiers ever print both `X` and `X/feed`, `/topics/X/feed/` is the feed of `X` and that page cannot be reached
  (no stored descriptor holds a slash).
- `rights` names the licence above; `link rel="license"` gives its address.

A real entry, from `/d/56K251/feed/` on the local database on 2026-12-25. The change event behind it was written by
a script for the trial and rolled back afterwards (no refresh has recorded a change yet), which is why it reads
"from no status printed":

```xml
<entry>
  <title>56K251: status changed from no status printed to HANGEND KAMER</title>
  <link href="http://localhost:8000/d/56K251/" rel="alternate"/>
  <published>2026-12-25T09:58:26+00:00</published>
  <updated>2026-12-25T09:58:26+00:00</updated>
  <id>http://localhost:8000/changes/#event-2</id>
  <summary type="html">&lt;p&gt;Status as printed. Dossier &lt;a href="http://localhost:8000/d/56K251/"&gt;56K251&lt;/a&gt;: &lt;span lang="nl"&gt;Wetsvoorstel tot wijziging van het Wetboek van economisch recht, teneinde krimpflatie en andere voor de consument misleidende marketingpraktijken te bestrijden.&lt;/span&gt; (the title as the Chamber prints it).&lt;/p&gt;
&lt;p&gt;Before: no status printed&lt;/p&gt;
&lt;p&gt;After: &lt;span lang="nl"&gt;HANGEND KAMER&lt;/span&gt;&lt;/p&gt;
&lt;p&gt;Recorded on 25 December 2026 at 09:58 UTC. That is when this site noticed the change on reading the source again, not when it happened at the Chamber.&lt;/p&gt;
&lt;p&gt;Source: &lt;a href="https://www.dekamer.be/flwb/html/56/N/56K0251.html"&gt;official dossier page&lt;/a&gt;; SHA-256 of the stored copy that shows the change: e27bae2708d2450f551ae052241bc0df4ff0d7b72e9afa885e985f2f0d1d7c2c.&lt;/p&gt;
</summary>
  <link href="https://www.dekamer.be/flwb/html/56/N/56K0251.html" rel="via"/>
</entry>
```

(Line breaks between the elements were added here; the document has none.)

## Addresses that restore a view

| Address | Shows |
|---|---|
| `/d/<code>/compare/?from=<key>&to=<key>&lang=<nl\|fr\|de>` | The comparison of two versions in one language |
| the same with `&row=<n>&change=<n>&engine=<version>` | The same comparison with one change selected and its detail open |
| `/r/<number>/d/<code>/compare/?…` | The same, computed only from the texts frozen in release `<number>` |
| `/d/<code>/doc/<number>/cite/?block=<anchor>` | The reference of one paragraph, in five forms |

- `from`, `to` and `lang` may be left out (the first and last version, Dutch). A parameter that is unknown or given
  twice is refused with 400; an unknown version or language, or a row or change that is not part of the comparison,
  answers 404. Nothing falls back silently to another view.
- `row` and `change` number the changes as the comparison software counts them, written as the site writes them:
  digits only, from 0, no sign, space, separator or leading zero. Any other spelling (`+2`, `0_2`, `02`, digits of
  another script) names no change and answers 404; it is never read as the number it resembles.
- `engine` names the version of the comparison software the numbers belong to (now `diff-0.1`). When the site runs
  another version, the address answers 404 and says so, with or without a selected change, because the numbers may
  point elsewhere.
- A dossier with fewer than two versions has no comparison: its plain address `/d/<code>/compare/` is a page that
  says so (200), and the same address with any parameter answers 404.
- The address under a release is permanent for the texts: a release never changes. The marking of the differences
  is made by the comparison software running at that moment, and the page says so.
- The working comparison shows the address under the release only when the dossier's latest release holds exactly
  the two texts being compared, read from the same stored copies of the PDFs (the same digests), including the
  document whose sentence says that a version's text is identical to another's.

References (plain text in English, Dutch and French, BibTeX, CSL-JSON) are built by the server from stored facts
only: document number, title as printed, page and paragraph, language, the official address, when the stored copy
was taken and its SHA-256 digest, this site's address, and the release when it holds the cited fact. A change
between versions that software found says that they were found by software and not checked by an editor.

When a reference names a release:

- A paragraph: only when the release froze that paragraph, with the same anchor and the same words, inside one of
  its text versions, read from the PDF with the same digest. A release freezes the paragraphs of the versions it
  compares and no others (not a memorandum, not a report); for those the reference says "working copy" and the
  digest of the PDF identifies the text. The cite page says in which frozen version the paragraph is.
- A vote: only when the release froze that roll call with the same counts and the same names under each choice,
  read from the report with the same digest.
- A change: only when the release froze exactly the paragraphs compared, from the same copies of the PDFs.

A version can be a pointer: its document states that its text is identical to the text printed in another document.
The reference of a change then names the document the text is printed in and the document that makes the statement,
with the paragraph of that statement, and lists the official address and digest of both.
