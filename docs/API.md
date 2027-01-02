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
in no release, no paged list and no CSV file. Since `diff-0.3` (work item 19b) each entry also has
`line_ends_set_aside`, the words broken at the end of a printed line in one version and printed whole in the other
that the counts do not take for a change, and `heading_cuts`, the places where a stored block was divided at a
heading printed inside it before counting; both are whole numbers, 0 when nothing was read from the line ends. Since
`diff-0.5` each entry also has `moved`, the paragraphs that stand elsewhere in the later version, at least 80% alike;
before, they were counted under `removed` and `added`. `unchanged`, `reworded`, `moved` and `removed` together are the
paragraphs of the earlier version, and the same with `added` in place of `removed` those of the later one. Since `diff-0.6`
the text of a version holds no notes from the foot of a page (they stay in the text of the document), and a number that calls
such a note is written raised behind a word joiner: `Enabel`, U+2060, `⁸`.

Since the amendment sheets (work item 24) each entry under `amendments` in that answer also has `origin`,
`not_read`, `sub_amendment_of` and `signed_printed` (explained under "Amendments of a dossier" below), and `parts`
can hold the roles `marker` and `footnote`. Fields were added and none renamed, so the layout name
`parliamentgit-dossier-1` is unchanged. A release made from now on holds these fields; releases made before are as
they were.

Since the cross-check (work item 29) the working copy of a dossier also has a list `cross_checks`: one entry per
stored comparison of program methods (see "Cross-checks" below), empty until `cross_check` has run. Like
`change_summary` it is in no release and no paged list; the same rows are in `/downloads/cross_checks.csv`.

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
    "amendments": "/api/v1/dossiers/56K2/amendments/",
    "roll_calls": "/api/v1/dossiers/56K2/roll-calls/",
    "votes": "/api/v1/dossiers/56K2/votes/",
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
`null` when no text is stored). Of a PDF that holds its whole document twice, only the first copy is stored: `text.pages`
counts the stored pages, and `text.second_copy_from_page` (the page of the PDF on which the second copy starts) and
`text.note` are then given as well; both are absent otherwise, and a release freezes them in the same way. The column
`text_second_copy_from_page` of `documents.csv` holds the same page. `GET /api/v1/dossiers/55K3719/documents/?page_size=1`,
the entry in `results`:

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

### Amendments of a dossier: `/api/v1/dossiers/<code>/amendments/`

Added with work item 24. Order: document number of the sheet, then number of the amendment. One entry per amendment
found on a sheet whose text is stored, with the fields the dossier's own answer gives under `amendments` and, in
addition, `document_code`, `page` (the amendment on the site) and `source` (the stored copy of the sheet's PDF).

- `origin` is `software` for an amendment read in bulk and checked by no editor, `editor` for one read for a case
  file. `parser` names the reader's version.
- `not_read` is empty for an amendment that was read. Otherwise it holds the reason the reader gave for not placing
  its text, and `parts` then holds only the heading and the lines printed in brackets under it: read the amendment
  in the official PDF. Nothing is guessed. Since reader `amendments-0.9` `signed_printed` still holds the names under it
  when nothing that was not read puts them in doubt. Empty then means that the names are not given: the sheet may print
  some, or none.
- `parts` are in printed order; `role` is `heading`, `marker` (a line in brackets under the heading, as printed),
  `target`, `instruction`, `proposed`, `annex` (a proposal the sheet annexes to the amendment), `justification` or
  `footnote`; `text` keeps one printed line per line.
- `sub_amendment_of` is the number of the amendment this one amends when the sheet prints that, else `null`.
  `signed_printed` are the signature lines as printed. `withdrawn_printed` is the sheet's own marker. Nothing in an
  entry says whether the amendment was adopted.
- `reader_notes` (since reader `amendments-0.6`) lists the places where the quotation marks of the sheet did not tell the
  proposed wording from the instruction and the software settled it (`message`, `anchor`): by the other column beside
  it, by the announcements and closing marks of both, or by the heading of the next part. It is no list of every
  misprint: one that left the division clear is not in it. `amendments.csv` has the same in the column
  `reader_notes`, after `not_read`. Since `amendments-0.7` it also
  names what is printed with the amendment and was not read: a table in the justification, or a letter or opinion
  behind the names; since `amendments-0.8` with its first words, and also annexes to all amendments of the sheet.
- `incomplete` (since reader `amendments-0.8`) is `true` when something the sheet prints with the amendment is not in
  `parts`: the amendment was not read (`not_read`), or a table or an annex was left out (`reader_notes`). An empty
  `not_read` alone does not mean that everything is there. `amendments.csv` has `yes` or `no` in the column `incomplete`.
  A translation in a third column (German, one sheet) is outside this service and does not count as missing. The answer below was made before the field was added.

`GET /api/v1/dossiers/56K1957/amendments/` on 2026-12-25 (the envelope said `"count": 1`; of the 24 parts the
heading, target, instruction and proposed wording in Dutch are shown, and long texts are cut with "…"):

```json
{
 "document": "002",
 "number": 1,
 "sponsor_printed": {"fr": "M. Van Hecke et Mme Hugon Lecharlier", "nl": "de heer Van Hecke en mevrouw Hugon Lecharlier"},
 "withdrawn_printed": {"fr": "", "nl": ""},
 "sponsors": [
  {"name_printed": "Van Hecke", "listed_author": null},
  {"name_printed": "Hugon Lecharlier", "listed_author": null}
 ],
 "parts": [
  {"language": "nl", "role": "heading", "anchor": "p2-1", "text": "Nr. 1 van de heer Van Hecke en mevrouw Hugon\nLecharlier"},
  {"language": "nl", "role": "target", "anchor": "p2-3", "text": "Art. 2"},
  {"language": "nl", "role": "instruction", "anchor": "p2-5", "text": "In de voorgestelde paragraaf 3, tussen het tweede\nen het derde lid, en lid invoegen, luidende:"},
  {"language": "nl", "role": "proposed", "anchor": "p2-7", "text": "“De organisator van de wapenexpo laat geen bezoe-\nkers jonger dan achttien jaar toe tot de wapenexpo. …"}
 ],
 "parser": "amendments-0.6",
 "origin": "software",
 "not_read": "",
 "sub_amendment_of": null,
 "signed_printed": [
  {"text": "Stefaan Van Hecke (Ecolo-Groen)", "anchor": "p3-9"},
  {"text": "Claire Hugon Lecharlier (Ecolo-Groen)", "anchor": "p3-9"}
 ],
 "document_code": "56K1957002",
 "page": "/d/56K1957/amendments/#a-002-1",
 "source": {
  "url": "https://www.dekamer.be/FLWB/PDF/56/1957/56K1957002.pdf",
  "kind": "pdf",
  "sha256": "8a240e66480909ed2800aaefa551298a50ee3f0c99bc3f4b43d0efec73d475f3",
  "content_sha256": "8a240e66480909ed2800aaefa551298a50ee3f0c99bc3f4b43d0efec73d475f3",
  "retrieved_at": "2026-12-25T14:17:52.092420+00:00",
  "origin": "live"
 }
}
```

The names under `sponsors` are the family names read from the heading. `listed_author` is always `null` for an
amendment read by software (`origin` `software`): no name on a sheet is joined to an author of the dossier page or
to a political group when no editor follows the link up. For an amendment of a case file (`origin`
`editor`) it is the author line the Chamber's dossier page prints for that sheet, with the group printed there,
linked only when exactly one listed author has that family name, and followed up by an editor. A group appears in an
entry read by software only where the sheet itself prints it, in `signed_printed`. In `signed_printed` a minister's
title and the name printed under it are one line, with the anchor of the title.

Since work item 26 (the person lookup) each entry of this list also has `signatories`: for each signature line, in
the order of `signed_printed` (which is unchanged), what `manage.py match_names` stored for the printed text.
`status` is `matched` (exactly one person of the legislature's roster has the name), `ambiguous` (several fit; none
is chosen), `government` (printed with a title of the government: joined to no member, whoever bears the name),
`not-a-name` (the reading of the sheet took other text for a name) or `none` (nobody of the roster has the name, for
instance a spelling the roster does not print). `key` is the person's key, the address of the person's page
`/m/<key>/`, and `null` unless matched; `origin` is always `software`: matched by software, not checked by an
editor; `reason` says why in words. Every field is `null` when the names were not matched yet. The outcomes are not
in the dossier's own answer or in a release, because they are made again at every run of `match_names`. Real entries
for the amendment above, on the local database copy on 2026-12-26:

```json
 "signatories": [
  {"text": "Stefaan Van Hecke (Ecolo-Groen)", "status": "matched", "key": "01227", "method": "namematch-0.1", "origin": "software",
   "reason": "The printed name is the full name of exactly one person of legislature 56."},
  {"text": "Claire Hugon Lecharlier (Ecolo-Groen)", "status": "matched", "key": "07108", "method": "namematch-0.1", "origin": "software",
   "reason": "The printed name is the full name of exactly one person of legislature 56."}
 ]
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

### Votes read from the plenary reports: `/api/v1/legislatures/<number>/votes/`

Work item 25. Every vote that `manage.py import_votes <legislature>` found in the integral reports of the plenary
sittings, read or not, with the questions put to it. **Read by software, checked by no editor** (`origin`
`software`, `reader` the version of the reader). The roll calls of editors' case files are not in this list; they are
under a dossier's `roll-calls`. Order: sitting number, then vote number. 404 when no plenary sitting of the legislature
is stored.

| Field | Meaning |
|---|---|
| `sitting`, `held_on`, `vote` | number of the sitting, its date as the Chamber's list of sittings gives it (a file that prints no date line of a sitting, or another date that its own closing line does not explain, is refused and nothing is read from it; a report of a sitting closed on a later day prints the earlier day at its top and the listed day in its closing line, and is read), number of the vote as printed |
| `form` | `named`: a vote by name, with a list of names. `count`: an electronic count: the report prints how many members answered yes, and no names |
| `read`, `not_read` | `read` is true for a vote the reader could read and the report does not state annulled: its counts as printed, and its names where the report prints them and they add up to the counts printed with them. Otherwise `not_read` gives the reason and the vote has no ballots |
| `status` | `annulled` when the report states the vote annulled (a sentence of the body such as "(Stemming nr. 43 is geannuleerd.)", or "(geannuleerd/annulé)" after its heading in the annex; since `vote-reader-0.3`): `read` is then false, `not_read` empty, the counts `null` and there are no ballots, whatever names the annex prints under it. `no-quorum` when the report states that the quorum was not reached ("65 leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt."; since `vote-reader-0.4`): the vote settled nothing and is no rejection, `read` is true, `at_vote.total` is the members who took part when the report prints that number (`null` after "Het quorum is niet bereikt." alone, as under the electronic count of sitting 49), and the counts and ballots are as printed. `null` for a vote taken |
| `names_not_printed` | why the report prints no names for this vote, whose counts are read: no annex of names (sitting 81), "Wegens technische redenen is het detail van de stemming niet beschikbaar" (sitting 140), or the file ending after a count with no name under it (sitting 145). Such a vote has no ballots. `null` when the names are printed (since `vote-reader-0.4`) |
| `conflicts` | what the report prints twice, differently, for this vote: a list of `{unit, words, values}`, each value `{source, place, what, value}` as printed (`source` "body of the report", "annex of the report", "Dutch column" or "French column"; `place` "paragraph n"). `unit` is `counts` (at the vote and with the list), `total` (the printed total and the sum of the counts, both in the body), `took-part` or `references` (the Dutch and the French question; `questions` lists the paragraphs of the markers whose questions print it). Both values are kept; nothing is corrected, and the names are those printed with the list. `[]` when there is none (since `vote-reader-0.4`) |
| `yes`, `no`, `abstain` | the counts printed with the list of names; `null` where the report prints none |
| `at_vote` | the counts printed at the moment of the vote in the body of the report |
| `language_group_counts` | only where the report prints counts per language group (columns `N`, `Tot.`, `F`); otherwise `null`. No counts per political group are printed in the reports, and none are made |
| `remarks_printed` | notes in brackets printed right after the vote (before the next speech) about how a member voted, as printed. They are **not applied** to the ballots. A note of that kind printed elsewhere in the report is attached to no vote; the page of the sitting lists it |
| `questions` | one entry per question (`not_read`: what of the question is not read and why, such as which earlier result a question carried over took, or its document numbers when the two languages print different ones; `null` when all of it is): the vote itself, and each further question the house applied its result to (`carried_over` true). `question` and `heading` are the report's own print; a question is given to a vote only when nothing but the sentences of the voting stands between it and the vote's marker, otherwise `question` is empty in both languages; `kind` is `amendment`, `article`, `point`, `whole` or `motion` only when the printed line says so in so many words (`kind_evidence`), otherwise `null` |
| `questions[].references` | the document numbers the report prints for the question: `printed` as in the report, `source` `question` or `heading` (the heading is used only when no question is printed; when a question printed before the vote was put to no vote, the list is empty and the page of the sitting says why), `dossier` the code of the stored dossier of that number in the sitting's legislature, or `null` when none is stored. This is the only link from a vote to a dossier; nothing is inferred from a date or a title |
| `ballots`, `page`, `source` | address of the names, the page of the sitting on this site, the stored copy of the report |

`GET /api/v1/legislatures/56/votes/?page_size=1&page=38` on 2026-12-26 (15 trial sittings read; `source` shortened):

```json
{
 "count": 340,
 "page": 38,
 "pages": 340,
 "page_size": 1,
 "max_page_size": 200,
 "order": "sitting number, then vote number, ascending",
 "next": "http://localhost/api/v1/legislatures/56/votes/?page=39&page_size=1",
 "previous": "http://localhost/api/v1/legislatures/56/votes/?page=37&page_size=1",
 "results": [
  {
   "legislature": 56,
   "sitting": 19,
   "held_on": "2024-12-19",
   "vote": 38,
   "form": "named",
   "read": true,
   "not_read": "",
   "yes": 90,
   "no": 0,
   "abstain": 45,
   "at_vote": {"yes": 90, "no": 0, "abstain": 45, "total": 135},
   "language_group_counts": null,
   "remarks_printed": [],
   "origin": "software",
   "reader": "vote-reader-0.2",
   "ballots": "/api/v1/legislatures/56/votes/19/38/ballots/",
   "page": "/sittings/56/19/#v38",
   "source": {"url": "https://www.dekamer.be/doc/PCRI/html/56/ip019x.html", "kind": "plenary-report", "sha256": "270bae4314003cc1ca81a5fa61970af187cb19449053d10d17790cb9587fcdaa"},
   "questions": [
    {
     "paragraph": 2041,
     "carried_over": false,
     "question": {"nl": "", "fr": ""},
     "heading": [
      {"text": "59 Centrale Toezichtsraad voor het Gevangeniswezen – Begroting 2025 (502/1-3)", "language": ""},
      {"text": "59 Conseil central de surveillance pénitentiaire – Budget 2025 (502/1-3)", "language": ""}
     ],
     "kind": null,
     "kind_evidence": "",
     "references": [
      {"printed": "(502/1-3)", "dossier_number": "502", "documents": "1-3", "source": "heading", "dossier": "56K502"}
     ],
     "outcome": {
      "nl": "Bijgevolg neemt de Kamer de begroting 2025 van de Centrale Toezichtsraad voor het Gevangeniswezen aan.",
      "fr": "En conséquence, la Chambre adopte le budget 2025 du Conseil central de surveillance pénitentiaire."
     },
     "report_anchor": "_Toc194486543"
    }
   ]
  }
 ]
}
```

### Ballots of one vote: `/api/v1/legislatures/<number>/votes/<sitting>/<vote>/ballots/`

The names printed under one vote, each with the answer it is printed under. Order: the name as printed. The list is
empty for an electronic count and for a vote that was not read; 404 when no such vote is stored. A name is the
report's print (family name first): it is joined to no political group, and a ballot says how a member voted on that
question, not why. Since work item 26 each entry also has `person`: what `match_names` stored for the printed name,
with the fields of `signatories` above (`status` `matched`, `ambiguous` or `none`, `key`, `method`, `origin`
`software`, `reason`), or `null` when the names of the legislature were not matched yet. Real entries (before the
person lookup; they now end with `"person": …`) of
`GET /api/v1/legislatures/56/votes/80/2/ballots/?page_size=3` (`count` 132):

```json
 "results": [
  {"name_printed": "Aouasti Khalil", "choice": "yes"},
  {"name_printed": "Bacquelaine Daniel", "choice": "yes"},
  {"name_printed": "Bayet Hugues", "choice": "yes"}
 ]
```

### Votes that print a dossier's number: `/api/v1/dossiers/<code>/votes/`

The questions, among the votes read in bulk, for which the report prints this dossier's number. An entry has the
fields of an entry of `questions` above plus `vote`, the vote it was put to (the fields of the list above without
`questions`). Order: date of the sitting, sitting number, position in the report. Empty when no report that was read
prints the number, which also happens when the sitting of the vote has not been read: `/sittings/<legislature>/`
shows which sittings were. On 2026-12-26 `/api/v1/dossiers/56K1405/votes/` had `count` 76 (76 questions put to
46 votes of sitting 123).

### Passages printed under an article heading: `/api/v1/dossiers/<code>/passages/`

Work item 28. This list and the next answer "not found", and the index and a dossier's links leave them out, unless
the deployment sets `DISCUSSION_SHOWN=1` (docs/DEPLOYMENT.md, "Reading the committee reports"); so do the two CSV
files below. One entry per passage: what a document of the dossier prints under one article heading, in one
language, in the commentary on the articles or the opinion of the Council of State of the main document, or in the
article-by-article discussion or the votes of a committee report. Found by software from the printed headings
(`origin` is always `software`) and checked by no editor; the tie to an article is the printed heading alone.
`articles` are the numbers the heading prints, in one spelling ("1er" is `"1"`; a range of whole numbers is spelled
out; `range_ends_only` is true when it prints a range between numbers that are not whole, of which only the two ends
are listed; `"unique"` is "Enig artikel" / "Article unique"). `numbering` says whose article numbers they are:
`document` (those of `numbering_document`), `preliminary-draft` (those of the preliminary draft printed in the same
document, never translated) or `uncertain`; `numbering_document` is the document whose versions the passage is shown
beside on the site, and null when it is shown beside none (always for the opinion, and for a heading that prints
numbers with dots only, whose `numbering` is `uncertain`); `numbering_note` says why. `blocks` is the passage as
printed, block by block, with the stored line ends; `vote_sentences` are the sentences in it that print a vote of the
committee. Order: document number, then the order of the headings. Nothing in an entry says that a passage led to a
change of the text. `GET /api/v1/dossiers/56K1845/passages/?page_size=1` on 2026-12-26, after the review (copy of the
local database, `DISCUSSION_SHOWN=1`; `count` 96; the first block shortened here):

```json
{"document": "001", "document_code": "56K1845001", "document_type": "WETSONTWERP - KAMER", "part": "commentary",
 "part_heading": "TOELICHTING BIJ DE ARTIKELEN / COMMENTAIRE DES ARTICLES", "reading": "", "language": "nl",
 "heading": "Art. 2", "articles": ["2"], "range_ends_only": false, "numbering": "document",
 "numbering_document": "56K1845001", "numbering_note": "The commentary speaks of the articles of the bill printed in this document.",
 "page_from": 10, "page_to": 10, "anchor": "p10-7", "line": 0, "blocks": [{"anchor": "p10-7", "page": 10, "text": "Art. 2"}],
 "vote_sentences": [], "page": "/d/56K1845/discussion/001/p10-7.0/", "reader_version": "sections-0.2 passages-0.1 basis-0.2",
 "origin": "software", "source": {"url": "https://www.dekamer.be/FLWB/PDF/56/1845/56K1845001.pdf", "kind": "pdf", "...": "..."}}
```

### Vote sentences of the committee reports: `/api/v1/dossiers/<code>/committee-votes/`

One entry per sentence of a committee report that prints a vote of the committee, exactly as printed (`sentence`).
`names_first` (article, amendment, text for the text as a whole, another part of it or another thing voted on, unnamed)
is what the sentence names first, a reading aid that says nothing
about the result; no result is derived from a sentence and none is joined to an amendment or to a member.
`under_heading` and `under_articles` are the article heading it is printed under (null and empty when it stands under
none, names the text as a whole, or names articles that the heading with dotted numbers before it does not print). `reading` is `first` or `second` as the report's first page prints, empty when it
prints neither. On 2026-12-26 `/api/v1/dossiers/56K1845/committee-votes/` had `count` 28; its first entry:

```json
{"document": "002", "document_code": "56K1845002", "reading": "first", "sentence": "Artikel 1 wordt eenparig aangenomen.",
 "language": "nl", "names_first": "article", "page": 11, "anchor": "p11-3", "under_heading": "Artikel 1",
 "under_articles": ["1"], "page_on_site": "/d/56K1845/doc/002/#p11-3", "reader_version": "reports-0.2 passages-0.1 basis-0.2",
 "origin": "software", "source": {"url": "https://www.dekamer.be/FLWB/PDF/56/1845/56K1845002.pdf", "kind": "pdf", "...": "..."}}
```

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

## Cross-checks

Each extraction step is answered by the program whose answer the site shows (the first way) and by one to three
other program methods written without its functions or rules. `manage.py cross_check <legislature>` stores the
answers side by side; the page `/checks/<legislature>/` lists them, disagreements first, and explains for every
check what its methods are, what they share and when they count as agreeing. No row is checked by a person:
agreement of methods is evidence, not proof.

An entry of `cross_checks` in `/api/v1/dossiers/<code>/`:

| Field | Meaning |
|---|---|
| `check` | `version-bounds` (where a version of the text starts and ends in its document), `pdf-text` (the stored text against a second reading of the PDF), `document-facts` (number and date of a document), `page-rules` (rules the dossier page must satisfy; one source, no second reading), `change-counts` (counts of changed paragraphs), `amendment-numbers` (the amendments on a sheet) |
| `document` | the document the entry is about, as on the dossier page (`56K0007001`); empty for an entry about the dossier as a whole |
| `language` | `nl` or `fr` for `change-counts`, otherwise empty |
| `verdict` | `agree` (every method that answered gives the same answer), `tolerance` (they differ by no more than the tolerance the page states for the check; never counted as agreement), `disagree`, `conflict` (the sources differ: the methods agree on what each source prints and the Chamber's documents print two different values, given in `printed`; neither agreement nor disagreement, and nothing is corrected), `unanswered` (fewer than two methods answered; `summary` says why and `reason_class` names the reason). `page-rules` has one source and no second method, so it is never `agree`: `holds` (no rule that could be tested is broken, which does not say the page was read rightly), `broken`, `unanswered` (no rule could be tested) |
| `summary` | one or two sentences: what differs and by how much |
| `reason_class` | for `unanswered`: the reason as a fixed key of the check (for example `pointer`: the document only says that its text is that of another document); the page `/checks/<legislature>/` lists every check's keys in words. Empty otherwise |
| `printed` | for `conflict`: what each source prints, a list of `{value, source, place, read_by}` (at least two entries, each from a different source, each with the two or more readings of that source that give it). `source` is one of a fixed list: `dossier page`, `cover of the PDF`, `body of the report`, `annex of the report`, `Dutch column`, `French column`, `amendment sheet`, `register of the members`. An empty list otherwise |
| `difference` | the size of the difference in the check's own unit (blocks, characters and lines, paragraphs, values); 0 when the methods agree |
| `methods` | a list, the first way first: `name`, `version`, `answer` (an object, or `null`), `reason` (why there is no answer), `shares` (the input this method has in common with others). For `page-rules` one entry per rule: `answer` is `{holds, detail}`, or `null` when the page prints no values to test the rule with (`reason` says which) |
| `compared_at` | when the row was made (UTC) |

For `version-bounds` an answer holds `from` and `to` (anchors of the first and last paragraph), `from_index` and
`to_index` (their place among the paragraphs of the document), `from_page`, `to_page`, the first words of both
paragraphs, and for the shared-wording method `aligned_with` and, where the words at the start or the end are not shared,
`from_range` or `to_range` (the earliest and the latest paragraph it allows; the row then does not count this method
among those that agree, and its summary says so; `reason_class` is `amended-edge` when no other method gives a paragraph). `annex_from` is the anchor of the first paragraph of an annex behind an adopted text, where the run of articles and the shared wording stop reading; the bookmark method gives `first_page` and
`last_page` only, so it is not counted among the methods that "give the same first and last paragraph": `summary`
names the bookmark apart, and when the bookmark is the only answer beside the first way the verdict is `tolerance`,
never `agree` (its summary begins "No other method gives paragraphs"). In the CSV file `methods_answered` counts
the bookmark too. This check has no tolerance: any difference in the first or the last paragraph is a disagreement. For a
document of the other house the stored key is its full code, since one dossier can list several under one number. A stored row is about the text as it
was when `compared_at` was written: a text stored again since then is not cross-checked until the command runs
again, and the pages say so.

The header of `/downloads/cross_checks.csv` and a real row (56K1550 document 001 on 2026-12-26; `answers` is the
`methods` list above as JSON in one cell, shortened here):

```text
dossier,check,document,language,verdict,methods_answered,summary,difference,answers,compared_at,origin,source_url,source_sha256,source_retrieved_at
dossier=56K1550 check=version-bounds document=56K1550001 verdict=disagree methods_answered=4 difference=4
summary=Against the first way: the run of numbered articles starts 4 blocks later; the wording shared with another document ends 2 blocks earlier. The PDF's bookmark puts the bill on pages 96 to 123, where every answer starts and within which every answer ends. Tolerance: 6 blocks at the start, none at the end. Without the wording shared with another document the other methods agree within the tolerance.
answers=[{"name":"headings and closing lines","version":"stagefinder-0.2","answer":{"from":"p96-17","to":"p123-2","from_page":96,"to_page":123,"from_index":1721,"to_index":2284,…},…},{"name":"run of numbered articles","version":"article-run-0.1",…},…]
origin=software source_url=https://www.dekamer.be/FLWB/PDF/56/1550/56K1550001.pdf
```

On 2026-12-26 the file had 6,339 rows on the local database (6,315 of legislature 56, 24 of legislature 55) and
7.2 MB. What the rows of that run say, per check, is in README.md under "Verified".

## CSV files

The page `/downloads/` lists the files, the terms of reuse and the data dictionary (every column with its meaning).
The dictionary and the files come from one definition, `releases/datasets.py`, so that page is the reference for
the columns.

| File | One row is |
|---|---|
| `/downloads/dossiers.csv` | a dossier |
| `/downloads/documents.csv` | a document listed on a dossier page |
| `/downloads/text_versions.csv` | a version of a bill's text located in the stored documents |
| `/downloads/amendments.csv` | an amendment found on an amendment sheet whose text is stored, read or not |
| `/downloads/roll_calls.csv` | a question of a dossier decided by a roll call, for the case files of editors |
| `/downloads/votes.csv` | a question put to a vote that software read from a plenary report (work item 25), read or not |
| `/downloads/ballots.csv` | a name printed under a roll call of a case file or under a vote read in bulk |
| `/downloads/roster.csv` | a form of a person's name that a source prints in one legislature (work item 26) |
| `/downloads/register_lines.csv` | a dated line of the Chamber's member register: a seat or a political group (work item 26) |
| `/downloads/cross_checks.csv` | one comparison of program methods: one dossier or document under one check |
| `/downloads/passages.csv` | a passage a document prints under an article heading (work item 28): where it stands and whose numbering it follows, not its text |
| `/downloads/committee_votes.csv` | a sentence of a committee report that prints a vote of the committee, as printed (work item 28) |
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

The header of `/downloads/amendments.csv` as work item 24 made it (work item 26 added four columns after `signed_printed`; the
current header is shown further down), and what a row holds for an amendment that was not read
(56K0963003 no. 6 on 2026-12-25; the empty cells are left out here; since `amendments-0.9` `signed_printed` holds its names):

```text
dossier,document,number,sub_amendment_of,heading_nl,heading_fr,withdrawn_printed_nl,withdrawn_printed_fr,signed_printed,target_nl,target_fr,instruction_nl,instruction_fr,proposed_nl,proposed_fr,justification_nl,justification_fr,first_anchor,not_read,reader_version,origin,source_url,source_sha256,source_retrieved_at
dossier=56K963 document=56K0963003 number=6 heading_nl=de regering heading_fr=gouvernement first_anchor=p10-1
not_read=amendment 6 (nl): a line in capitals at p16-1 is not a heading the reader knows ('ADVIES VAN DE RAAD VAN STATE'); amendment 6 (fr): a line in capitals at p16-2 is not a heading the reader knows ('AVIS DU CONSEIL D’ÉTAT'); amendment 6: the text at p18-17 stands in several columns within one language (a table?), which the reader does not rebuild
reader_version=amendments-0.6 origin=software source_url=https://www.dekamer.be/FLWB/PDF/56/0963/56K0963003.pdf
```

In that file `origin` is `software` for an amendment read in bulk and `editor` for one read for a case file; the
text columns keep one printed line per line and put a blank line between two paragraphs. On 2026-12-25 the file had
223 rows on the local database: 220 read by software from the 20 trial sheets (4 of them not read) and 3 of case
files.

The header of `/downloads/votes.csv` (work item 25) and what two rows hold (the empty cells, the French sentences and the source columns are left out here): a
question the result of vote 2 of sitting 19 was applied to, and a vote of sitting 81, whose report has no annex, read
without names (`vote-reader-0.4`, 2026-12-26):

```text
legislature,sitting,held_on,vote,form,read,not_read,status,names_not_printed,conflicts,paragraph,carried_over,question_not_read,question_nl,question_fr,heading_printed,kind,kind_evidence,dossiers_printed,references_printed,reference_source,outcome_nl,outcome_fr,yes,no,abstain,yes_at_vote,no_at_vote,abstain_at_vote,total_at_vote,language_group_counts,remarks_printed,report_anchor,reader_version,origin,source_url,source_sha256,source_retrieved_at
legislature=56 sitting=19 held_on=2024-12-19 vote=2 form=named read=true paragraph=1086 carried_over=true
question_nl=Stemming over amendement nr. 5 van Sofie Merckx op littera A50120. (501/3) heading_printed=20 Kamer van volksvertegenwoordigers – Begroting 2025 – Aangehouden amendementen (501/2-3) / 20 Chambre des représentants – Budget 2025 – Amendements réservés (501/2-3)
kind=amendment kind_evidence=Stemming over amendement
dossiers_printed=501 references_printed=(501/3) reference_source=question outcome_nl=Bijgevolg is het amendement verworpen.
yes=32 no=102 abstain=0 yes_at_vote=32 no_at_vote=102 abstain_at_vote=0 total_at_vote=134 report_anchor=_Toc194486504 reader_version=vote-reader-0.2 origin=software
legislature=56 sitting=81 held_on=2025-12-11 vote=1 form=named read=true paragraph=41 carried_over=false
names_not_printed=the report has no annex of names (“Detail van de naamstemmingen”): it prints this vote once, without names
outcome_nl=De agendawijziging is aanvaard; er zijn 76 deelnemers. yes_at_vote=75 no_at_vote=0 abstain_at_vote=1 total_at_vote=76
report_anchor=_Toc225418784 reader_version=vote-reader-0.4 origin=software
```

`legislature`, `sitting` and `vote` join a row to the ballots file. A vote the result of which was applied to further
questions has one row per question, with the same counts on each: count votes by the distinct
(`legislature`, `sitting`, `vote`), not by rows. On 2026-12-26 the file had 489 rows on the local database (the 340
votes of the 15 trial sittings; 338 read, 2 not) and 0.4 MB, produced in 0.2 s; `ballots.csv` had 46,417 rows (46,043
of votes read in bulk, 374 of case files) and 9.3 MB, produced in 1.7 s. The ballots of a whole legislature will be
about ten times that: the file is streamed, as all files are.

On 2026-12-26 `/downloads/passages.csv` had 17,205 rows on the copy of the local database (16,817 from main
documents, 388 from the 20 committee reports stored) and 8.9 MB, produced in 4.4 s; `/downloads/committee_votes.csv`
had 485 rows and 0.2 MB. Their headers:

```text
dossier,document,document_type,part,part_heading,reading,language,heading,articles,range_ends_only,numbering,numbering_document,numbering_note,page,to_page,anchor,line,to_anchor,page_path,reader_version,origin,source_url,source_sha256,source_retrieved_at
dossier,document,reading,language,sentence,names_first,under_heading,under_articles,page,anchor,reader_version,origin,source_url,source_sha256,source_retrieved_at
```

Since work item 26 `amendments.csv` has four more columns after `signed_printed`: `signed_person_keys`,
`signed_name_match` and `signed_name_match_reasons` give, for each signature line in the same order (separated by
“; ”, the reasons by “ | ”), the key of the person the printed name was joined to, the outcome and the reason, as in
`signatories` of the JSON above; `name_match_method` the version of the rules. A cell is empty for a line, or all
are, when the names were not matched yet. `ballots.csv` has `person_key`, `name_match` and `name_match_reason` after
`choice`. Every join is matched by software, not checked by an editor, and only when exactly one person of the
legislature's roster has the name. Headers on 2026-12-26:

```text
dossier,document,number,sub_amendment_of,heading_nl,heading_fr,withdrawn_printed_nl,withdrawn_printed_fr,signed_printed,signed_person_keys,signed_name_match,signed_name_match_reasons,name_match_method,target_nl,target_fr,instruction_nl,instruction_fr,proposed_nl,proposed_fr,justification_nl,justification_fr,first_anchor,not_read,reader_version,origin,source_url,source_sha256,source_retrieved_at
legislature,sitting,held_on,vote,name_printed,choice,person_key,name_match,name_match_reason,origin,source_url,source_sha256,source_retrieved_at
```

`roster.csv` gives one row per name form of a person in a legislature: from the Chamber's member register (its data
service, data.dekamer.be) or from the author lines of dossier pages that carry the person's member key; the two keys
are joined by the full name, never by the number. `register_lines.csv` gives the seats and the political groups the
register prints, with the begin and end it prints. The service says of its own data that they are test data, not
necessarily complete or up to date: a row of that file says what it printed when it was read, never which group a
person belongs to. Neither file holds anything else about a person: no date of birth, address, e-mail, photograph or
language group is read into them (the stored copies of the service's answers are kept whole and carry fields the
site never reads, among them a language code per line; see `LICENSE-DATA.md`). Real lines on the local database copy, 2026-12-26 (327 and 367 rows):

```text
legislature,person_key,member_key,register_number,source,name_printed,family_name,given_name,lines,origin,source_url,source_sha256,source_retrieved_at
56,07757,07757,7757,dossier-page,"Staf, Aerts",Aerts,Staf,127,software,https://www.dekamer.be/flwb/html/56/N/56K1970.html,b84561ce2a1aefafd324a727db6b5f066f1f7f16a0c9492d75ee0d0d136788a5,2026-12-24T16:47:25.549063+00:00
legislature,person_key,register_number,line_number,kind,name_printed,label_nl,label_fr,body_path,function,begin,end,status_printed,origin,source_url,source_sha256,source_retrieved_at
56,actr_207,207,70629,seat,"Vandenbroucke, Frank",PLENUMVERGADERING,SEANCE PLENIERE,/Wetgevende macht/Kvvcr/Leg 56/Plenum/PLENUMVERGADERING,Lid-Kamer/Plenum lid,2024-06-09,2025-02-03,passive,software,https://data.dekamer.be/opda/orgn/10516,39c8674ecf04ab654d88ba94ab421460b1de4068b82455d7eee573bfa780371a,2026-12-26T08:50:25.358584+00:00
```

Real first lines of `/downloads/ballots.csv` (before work item 26 added its three columns):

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
- `engine` names the version of the comparison software the numbers belong to (now `diff-0.6`). When the site runs
  another version, the address answers 404 and says so, with or without a selected change, because the numbers may
  point elsewhere. An address copied while the site ran `diff-0.2` therefore answers 404 with that explanation.
- A dossier with fewer than two versions has no comparison: its plain address `/d/<code>/compare/` is a page that
  says so (200), and the same address with any parameter answers 404.
- The address under a release is permanent for the texts: a release never changes. The marking of the differences
  is made by the comparison software running at that moment, and the page says so.
- The working comparison shows the address under the release only when the dossier's latest release holds exactly
  the two texts being compared, read from the same stored copies of the PDFs (the same digests), including the
  document whose sentence says that a version's text is identical to another's, and only when the working
  comparison read nothing from the stored line ends (no word broken at a line end set aside, no block divided at a
  heading). A release holds each paragraph without its line ends, so its comparison is made without them and can
  show more changes; its page says so.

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
