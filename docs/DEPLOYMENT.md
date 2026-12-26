# Deployment notes

Status on 24 December 2026: on the authoring machine the application has run only with SQLite and Django's
development server. The automatic checks on GitHub ran once and passed: migrations and all tests on PostgreSQL 16
(including the trigger that protects source snapshots), the deployment checks in public mode, the build of the
front-end file, and the container image built and started with compose until `/healthz` answered. **Not yet done
by anyone: importing a case inside the containers, the public profile with TLS, and a real deployment.** Record
what you verify in `README.md` under "Verified".

## What runs

| Part | What it is |
|---|---|
| `web` | Django under gunicorn (2 worker processes of 4 threads each), port 8000, reads the evidence archive read-only |
| `db` | PostgreSQL 16 |
| `migrate` | one-shot: applies migrations, then exits |
| `import` (profile `tools`) | one-shot commands that write: import a case, check it, publish a release, read a legislature's pages and texts |
| `proxy` (profile `public`) | Caddy; terminates TLS and forwards to `web` |

The public site has no write path. The only login is the editor's review desk at `/review/`.

## First start (local, no TLS)

```
cp .env.example .env                 # set DJANGO_SECRET_KEY to a long random value
docker compose up -d --build --wait
curl --fail http://127.0.0.1:8000/healthz
```

The feeds and the "Follow" links need the site's address: for a local trial add `SITE_URL=http://localhost:8000` to
`.env` (see "Feeds"). Without it the pages work and show no feed link.

## Bringing a case in

Official files are not in the repository. Either put copies in `var/inbox/` and name them in the manifest (`file`
and `retrieved_at`), or leave `file` out and let the importer fetch them.

```
docker compose run --rm import import_case 55K3719 --offline     # from var/inbox/
docker compose run --rm import import_case 55K3469               # live: dekamer.be only, 5 s between requests
docker compose run --rm import check_case 55K3719
docker compose run --rm import publish_release 55K3719 --note "First release"
```

A manifest that lists `file` entries must be imported with `--offline`; without that flag every source is fetched
again. Set `SOURCE_CONTACT` in `.env` before fetching, so the source site's operators can reach you; it is sent
in the User-Agent. Do not raise the request rate: 5 seconds is the Crawl-delay in dekamer.be's robots.txt as read
on 24 December 2026; read it again before any bulk work.

## Review desk

```
docker compose run --rm import createsuperuser
```

Then open `/review/`. Review items can be resolved or dismissed with a note; everything else there is read-only.

## Public deployment

1. In `.env`: `DJANGO_HTTPS=1`, a real `DJANGO_SECRET_KEY` (a placeholder is refused), `DJANGO_ALLOWED_HOSTS` and
   `DJANGO_CSRF_TRUSTED_ORIGINS` for your host, `SITE_ADDRESS=your.host`, `SITE_URL=https://your.host` (required:
   the application does not start in public mode without it; see "Feeds"), and a database password of your own in
   both `DATABASE_URL` and the `db` service.
2. `docker compose --profile public up -d --build --wait`
3. `docker compose run --rm import check --deploy --fail-level WARNING`

## Reading a whole legislature

```
docker compose run --rm import import_legislature 56
```

This reads the dossier page of every number of the legislature, one request per five seconds (the pause the Chamber's
`robots.txt` asks for; read again on 24 December 2026). Expect about three hours for 2,000 numbers. It can be
stopped and run again: pages read in the last 30 days are not fetched twice (`--refresh-days`); numbers that have no
page are not remembered and are asked again on each run. It never touches a
dossier that has a case file or records made from one. It stops by itself at the end of the numbering, when requests
keep failing, or when the site answers with something that is not a dossier page. One line per number is written to
the `bulk` volume (`/app/var/bulk`); the command ends with an error when any page could not be read, and names them.
A page the parser cannot read is a parser gap: its saved copy is the evidence to extend the parser with.

```
docker compose run --rm import reparse_pages 56 --dry-run
docker compose run --rm import reparse_pages 56
```

Run this after the dossier-page parser changes (its version is in `sources/fiche.py`). It reads the stored copy of
every dossier page of the legislature again with the current parser and makes no request. A dossier whose records
come out the same is not written; one that differs is written in its own transaction through the same code as a page
import (texts are kept, their XML and the versions found by software are rebuilt), and gets a run of origin
`reparse` with the parser version. Its overview then says "Stored copy read again on" that day, after the day the
site was last read; the run does not count as a reading of the site, so the refresh period of `import_legislature` is
unaffected. The versions are rebuilt with the finder of the code that runs the command, so run it with the code that
last ran `find_versions`. `--dry-run` reports the same
figures and writes nothing to the database; `--from` and `--to` bound the dossier numbers. The command prints how many
dossiers changed, were unchanged or were skipped because they have a case file, and for each field how many dossiers
changed in it; one line per dossier examined, with its outcome and for a changed dossier the values before and
after, goes to the `bulk` volume (`56K-reparse-*.jsonl`), so a run that changes nothing still writes a full log. A
legislature or a range of numbers with no stored dossier ends with an error and writes no log. A stored page the current parser refuses, a copy missing from the archive and a dossier
another import wrote meanwhile keep their records, are named, and make the command end with an error. It can be run
again at any time: a second run changes nothing. On 25 December 2026 it took 21 seconds for 1,961 pages on SQLite.

```
docker compose run --rm import import_texts 56
```

Run it after the pages are in. For every dossier without a case file that lists an adopted text, it fetches the PDF
of the main document and of each adopted text at the same pace, and stores their text; other documents, dossiers
without an adopted text and Senate documents are not requested. Expect about eight seconds a document: some 1,300
documents for legislature 56. `--limit N` stops after N dossiers (not an error); `--from` and `--to` bound the dossier
numbers. It can be stopped and run again: a stored document is skipped, and a PDF already in the archive is read from
there without a request, which is also how texts are rebuilt after a new extractor version. A document listed as
larger than the fetch limit (8 MB) is not requested. A PDF that cannot be read (a scan, more than 600 pages) is kept
and reported; `--refetch-unreadable` asks the site once more for those, for a download that arrived damaged. The run
stops by itself when requests keep failing or the site answers with something that is not a PDF. One line per
document goes to the `bulk` volume (`56K-texts-*.jsonl`); the command ends with an error when any request failed or
any document could not be read. Texts stored this way do not make a dossier an editor's: `import_legislature` still
refreshes its page and keeps the texts. No review items are opened for dossiers read in bulk. If a case file is
later written for such a dossier, `import_case` removes the texts the file does not name.

```
docker compose run --rm import import_texts 56 --scope main
```

The texts of pending bills. With `--scope main` the same step obtains the main document of every dossier whose
main document has no current text, whether or not the dossier lists an adopted text, and requests nothing else; without
the option nothing changes. The rules are those above (the archive before a request, one request per five seconds, the
8 MB and 600-page limits, one document per transaction, the log, the error exit, dossiers with a case file left
alone). The order is fixed and read from the type label printed for the main document: first the bills (labels that
start with WETSONTWERP, WETSVOORSTEL or OVERGEZONDEN ONTWERP), then the other proposals (other labels that start with
VOORSTEL: resolutions, revisions of the Constitution, changes to the Rules), then everything else (reports, lists,
budgets); inside each group the dossier with the highest number first. Before the first request the command prints
how many documents are to be obtained, how many of them need a request, how many are in the archive (an address
whose last answer was not a PDF, such as a maintenance page, counts as a request: it is asked for again; with
`--refetch-unreadable` every document in the archive may add a request, and the announcement counts them), how many
are listed over the size limit and how many have no file, and the estimated duration (requests times the pause plus
2.2 seconds, the reading time measured in the trial of 25 December 2026). With this scope `--limit N` is the largest
number of requests of the run, not a number of dossiers: documents that need no request are always gone through, and
reaching the limit is not an error. For legislature 56 on 25 December 2026 the announcement was 1,543 requests and
185 minutes. A document that cannot be read (five main documents of legislature 56 have more than 600 pages) is read
from the archive again on every run and reported each time, so every run of this scope ends with an error until the
page limit or the reader changes; the other documents are stored all the same. A pending dossier gets no version of
its text and no comparison: the finder looks only at dossiers that list an adopted text.

Each time a text is stored, the versions of the bill's text are looked for again in that dossier's stored texts
(the bill as introduced, each adopted text) and kept as versions "found by software", which the comparison page
shows with that warning. Nothing is stored for a document whose opening or closing marks are not found, whose kind
is not handled (budgets, revisions of the Constitution, committees of inquiry, changes to the Rules), that is mostly
tables, that holds only some articles of the bill (one committee's part of a programme law), that is the second or
a later bill a committee split off, whose statement of identity names only some pages of the other text, or whose
Dutch and French text found differ by more than a fifth in length; the log line of that document says why. Texts stored before this step existed have no versions until the command below is
run once. Run it also after the finder itself changes; it rebuilds the versions of all bulk dossiers without any
request:

```
docker compose run --rm import find_versions 56
```

It prints how many dossiers have two or more versions and each reason for a refusal, and writes one line per
dossier to the `bulk` volume (`56K-versions-*.jsonl`). Dossiers with a case file are left alone.

### Reading the amendment sheets

```
docker compose run --rm import import_amendments 56 --dry-run
docker compose run --rm import import_amendments 56
```

Run it after the pages are in; it does not depend on `import_texts`. For every dossier without a case file it
fetches the PDF of each document the dossier page lists as an amendment sheet, at the same pace and through the same
fetcher as the texts, stores the copy and its text, and reads the amendments. `--dry-run` asks nothing and prints
the plan: how many sheets are listed, how many are up to date, how many will be read again from stored text or from
the archive without a request, how many will be asked of the site and how long that takes, and how many are not
asked for (no file on the dossier page, or listed as larger than the fetch limit). On 25 December 2026 the plan for
legislature 56 was 807 sheets listed, 20 up to date, 784 to ask of the site (about 91 minutes: 65 of them waiting
between requests), 2 without a file and 1 over the limit.

`--limit N` stops after N sheets for which the site was asked or a stored text was read (not an error); `--from` and
`--to` bound the dossier numbers. A sheet that is up to date is not counted, and neither is a sheet for which nothing
can be done (no file on the dossier page, listed over the fetch limit, an archived copy that cannot be read): those
are reported on every run without using up the limit, so the same command with the same limit goes on where the last
run stopped. A sheet whose request fails, or whose answer is not a PDF, is asked for again on every run and does
count: when the log shows such sheets, use a limit larger than their number. The command can be stopped and run
again: a sheet read by the running reader is skipped, and after an upgrade that changes the reader every stored sheet
is read again from its stored text without a request (if the database refuses what was read from one sheet, that
sheet is logged as a problem, its earlier reading is kept and the run goes on). It stops by itself when requests keep
failing or the site answers with something that is not a PDF (`--stop-after-failures`, `--stop-after-not-pdf`). No
versions are looked for and no review items are opened.

What the reader cannot place it does not guess: an amendment with a table, with text across both language columns,
without a target line, with quotation marks that do not pair, printed before a gap in the numbering, followed by
something an amendment does not print after its justification (a heading in capitals such as an attached opinion of
the Council of State, a second justification heading, a target marked as new, an article line with quoted wording
after it), cut by a line that reads as a heading already on the sheet, or ending on a line that reads like a
signature the reader does not know, is stored as "not read" with the reason and with none of its text, and a
document without any amendment heading is stored as a refused sheet. A sheet also gets a note, and counts as read in
part, when lines before its first heading read like an amendment, when it does not start at the number after the
last amendment of the sheet listed before it (as far as that sheet was read; the note follows when that sheet is
read later), or when the first sheet of a dossier does not start at 1. All of it is shown on the dossier's
amendments page with a link to the official PDF. The sponsors of an amendment read by software are its heading and
its signature lines as printed: no name is joined to a listed author, a person or a political group. One line per sheet
goes to the `bulk` volume (`56K-amendments-*.jsonl`) with the outcome, the amendments read and not read, and each
reason. **The command ends with an error when any request failed, any file could not be read, or anything on a sheet
was not read**, so expect an error from a full run and read the log: on the trial of 20 sheets, 4 of 220 amendments
were not read. The overview of the legislature (`/overview/56/`) and `manage.py coverage 56` then say how many
sheets and amendments were read and how many dossiers have both a comparison and a read amendment. The amendment
lines of the comparison page are computed when the page is asked for; nothing else has to be run.

### The search index

`/search/` searches the Dutch titles and the stored paragraphs. On PostgreSQL it reads an index that `migrate` creates
empty (table `legislation_blocksearch` with a GIN index; the migration does not touch the table of text blocks, so it
takes no time and locks nothing). The index is filled by a command that makes no request:

```
docker compose run --rm import build_search_index
```

Run it once after the `migrate` of the upgrade that brings the search. It indexes one document text per transaction,
prints its progress every 50 documents (`--every N`), and can be stopped and run again: it goes on with the texts not
yet indexed. A text stored afterwards by `import_texts`, by `import_amendments` (the text of an amendment sheet is stored text
like any other: the search finds it, labels the passage "amendment sheet" and counts the sheets in its statement of
what is searched), by the nightly `refresh` or by the import of a case is indexed in the same transaction,
so the command is not needed after an import. Until every stored text is indexed the search page says how many are
not, and that their paragraphs are not found. `--rebuild` indexes every text again, for an upgrade that changes the
indexing rule (the release notes say so; a text indexed by another rule counts as not indexed). Each paragraph is
indexed in the PostgreSQL configuration of its stored language (dutch, french, german; "simple", the exact word, for a
paragraph whose language was not determined); the `unaccent` extension is not used, so no extension and no superuser
is needed. On a copy of the local database in a PostgreSQL 16.2 on a laptop (25 December 2026) the build took 54
seconds for 1,265 document texts and 1,087,328 paragraphs; the table with its index took 278 MB, the GIN index 43 MB
of that. On SQLite the command changes nothing and says so: there the page runs a simple search without an index and
labels it as such.

What a reader may report as an error and is not one: the PostgreSQL configurations do not index a language's very
common words (de, het, van in Dutch; le, la, de in French; der, die in German). The page names the places where such
a word was left out, and answers with status 400 and the reason when a query excludes one with a minus sign or holds
nothing else in every place searched; it also answers 400 for "titles only" with a language other than Dutch, since
titles are stored in Dutch only. On the laptop copy a search page took 0.1 to 0.4 s once the server had the index in
memory, with or without the filters on type and status, and 2 to 6 s for the first searches after a start (25
December 2026, while other work ran on the laptop; not the production machine).

### Counting the changed paragraphs

The dossier pages and `/overview/56/` show stored counts of the paragraphs unchanged, reworded, removed and added
between a dossier's earliest and latest version. They are stored by a command that makes no request:

```
docker compose run --rm import build_change_summary 56
```

Run it after every `migrate` of an upgrade, and after `import_texts`, `find_versions`, `reparse_pages` or the
import of a case: these replace the versions of the dossiers they touch, and the counts of those dossiers are gone
with them. It is also needed after an upgrade that changes the comparison or the finder, because a count made by
other code is not shown. Until it has run, the dossier says that its paragraphs have not been counted yet. After
it has written counts again, `cross_check 56 --check change-counts` (work item 29; no request, about a minute for
legislature 56) answers them a second way again: until then `/checks/56/` shows the answers about the counts as
they were, each with the name of the comparison that made them (`diff-0.2`), or none where the counts are gone. It
writes only what is missing (about a minute and a half for the 350 comparisons of legislature 56 on a laptop, two
seconds when nothing is missing), prints how many rows it wrote and each reason a count was not made, and
writes one line per dossier to the `bulk` volume (`56K-changes-*.jsonl`). For a legislature of which no dossier
is stored it stops with an error and writes nothing, so a mistyped number does not look like a finished count.

A count is not made when the two versions have no text in common in a language, and when a version found by
software runs on into an annex: the dossier then shows the reason instead of numbers and is named under the table
of `/overview/56/`. Since `stagefinder-0.2` the finder itself ends a version at the annex headings it knows
("Bijlage" or "Annexe" alone, in capitals, numbered, or followed by "bij" or "au"), so the count refuses only what
gets past it: a heading that opens with the word and continues otherwise ("Bijlage B bij de wet ...", "Bijlage
Europees formulier") after the last article, and any such heading before the date that closes a members' bill.
With the versions stored on 2026-12-25 this held back no dossier of legislature 56. An annex without such a
heading is not recognised and is counted as text.

The counts are part of the working-copy JSON of a dossier (`change_summary`) and of no release: running the
command, or losing the counts when versions are stored again, never makes a dossier publishable as changed.

```
docker compose run --rm import coverage 56
```

prints the coverage figures the overview page shows (dossiers stored, with an adopted text, with a comparison,
found by software, counted, waiting for a count). Use these figures, not a hand-kept total.

```
docker compose run --rm import sample_comparisons 56 --out /app/var/bulk/checklist-56.md --base-url https://your.host
```

writes a checklist of 30 comparisons found by software, the same ones on every run with the same `--seed`
(default 2026) and spread over the types of bill, for a person to read against the official PDFs. It refuses to
overwrite a file. Dossiers that were not counted are not drawn. When nothing can be drawn it says why: no dossier
of the legislature is stored, none of its comparisons was found by software (those an editor declared are not
sampled), or the counts are missing and `build_change_summary` has to run first. No total of the overview should
be quoted before that reading is done.

## Readers' reports and corrections

Readers send error reports at `/report/`; editors read them at the review desk and publish corrections, which
appear at `/corrections/`. Before the form opens, set `SITE_CONTACT` to the name and address of the person
responsible for the site: the form shows it, and without it the form is closed and collects nothing. The notice on
the form is a draft written without legal advice; read it before publishing.

The form promises periods that a daily job must carry out. Schedule once a day (cron or a compose job):

```
docker compose exec -T web python manage.py purge_reports
```

It erases reply addresses older than `REPORT_CONTACT_DAYS` (90) and deletes reports older than `REPORT_KEEP_DAYS`
(730); `--dry-run` only counts. It warns when reports have waited unread for longer than the first period.

The form tells readers that no network address is stored. The application's access log therefore records time,
request and status only. Anything placed in front of it (proxy, load balancer, host) must not keep client
addresses either, or the notice on the form must be changed to say how long they are kept.

## What to back up

| What | Where | Why |
|---|---|---|
| Database | volume `pgdata` (`pg_dump`) | releases live only here; they cannot be rebuilt bit for bit |
| Evidence archive | volume `archive` | the saved official pages and PDFs, one file per digest |
| Manifests | `manifests/` in the repository | the editor's links, text versions and expectations |

Everything else for the cases (documents, amendments, votes, XML, comparison) is rebuilt by importing the cases again
from the archive copies. After a restore, run `check_case` for every case. Dossiers read in bulk have no manifest:
without the database their pages come back only by running `import_legislature` again (which asks the site), and
their texts by running `import_texts` (which reads the archived PDFs and asks the site only for what is missing).

## Data for reuse

`/downloads/` offers one CSV file per table with a data dictionary, and `/api/v1/` paged lists; `docs/API.md`
describes both. Nothing has to be run or scheduled: each answer is produced from the database when it is asked for.
A CSV file is sent row by row and keeps one thread of the web service busy until the reader has the whole file.
How long that takes depends on the reader's line, not on the database: produced on the local database on 2026-12-25
(SQLite, 1,963 dossiers), the largest whole-table file (documents, 5,304 rows, 2.2 MB) took about 1 second and the
largest per-dossier paragraphs file (56K714, 121,511 rows, 29 MB) between 3.5 and 5.7 seconds over the runs made,
but a reader on a line of 5 Mbit/s needs about 47 seconds to receive those 29 MB.

That is why the web service runs gunicorn's threaded workers (`--worker-class gthread --workers 2 --threads 4` in
the `Dockerfile`), and why this must not be changed back to the default worker. `--timeout 30` is not a limit on
one answer: it is the time after which gunicorn stops a worker process that no longer reports. The default "sync"
worker reports only between two requests, so with it every answer that takes a reader more than 30 seconds to
receive is cut off part-way, after the status 200 was sent, and the reader keeps part of a file. A threaded worker
reports from its main loop while its threads answer, so a slow download is not cut and the other threads go on
answering pages. (Read in the source of the pinned gunicorn 27.0.1, `workers/sync.py` and `workers/gthread.py`, and
in its description of the `timeout` setting. **Not executed**: gunicorn does not run on the authoring machine, so
no slow download was made against a running container; do that once after the first deployment, for example
`curl --limit-rate 500k -o p.csv "https://<site>/downloads/paragraphs.csv?dossier=56K714"` must end without an
error after about a minute, with 29,228,902 bytes for the data as it was on 2026-12-25.) A test reads the
`Dockerfile` and fails when the worker class is changed.

What remains limited:

- Eight answers at a time (2 processes of 4 threads). Nothing bounds how long one slow reader holds a thread, so
  eight very slow downloads at once make every other page wait; a limit per address belongs in the proxy (see
  "Known gaps").
- When the web service is restarted (a deployment), a download still running is cut: gunicorn lets running
  answers finish for 30 seconds at most, and Docker stops a container 10 seconds after asking it to, unless
  `stop_grace_period` is set. The fetching program reports such a transfer as failed, because the answer is sent
  in chunks and the closing chunk is missing; a file is complete only when the transfer ended normally.
- The paragraphs of the whole collection (1,164,686 rows, 411 MB, 38 seconds to produce) are not offered as one
  file; they are offered per dossier. If downloads come to keep the threads busy, write the files with a command
  and let the static file server send them (noted in `releases/downloads.py`).

The terms on `/downloads/` and the rights statement of the feeds name the licence of the site's own compilation
from two settings: `DATA_LICENCE_NAME` and `DATA_LICENCE_URL` (an `https://` address). When neither is set the
licence is CC BY 4.0 with its address, the choice of this project's owner (`LICENSE-DATA.md`); `.env.example`
carries the same two values. Someone who publishes another collection names their own licence there; a name
without an address is shown without a link, and `DATA_LICENCE_NAME=` with nothing after it makes the page say
"licence not yet chosen by the publisher". An address without a name, or one that is not `https://`, stops
startup. Restart the web service after changing them.

### Feeds

`/changes/feed/`, `/d/<code>/feed/` and `/topics/<descriptor>/feed/` are Atom feeds of the changes the nightly
refresh records (`docs/API.md`, "Feeds of recorded changes"). Nothing has to be run or scheduled for them: a feed is
made from the table of changes when it is asked for, and holds the newest 100.

- **`SITE_URL`** is the address readers reach the site under, as `https://your.host` (a port may follow; no path).
  Every address in a feed and the id of every entry is built from it, never from the `Host` header of the request.
  With `DJANGO_HTTPS=1` the application refuses to start without it, and refuses an `http://` address. Left empty
  outside public mode, the feeds are offered only with `DJANGO_DEBUG=1` (from the address of the request, for local
  trials); otherwise they answer 404 and the pages show no "Follow" link.
- **Do not change `SITE_URL` once readers follow the site** unless the site really moves: the id of every entry
  holds it, so every feed reader shows all 100 entries of each feed as new once.
- A feed reader that sends back the `ETag` it received is answered `304` without a body when nothing changed.
  `Last-Modified` is sent, and `If-Modified-Since` honoured, only when the time of the feed is at least a minute
  old (it counts whole seconds, and two changes of one second could not be told apart); in the minute after a
  change, and on a site that has stored nothing, an answer has the `ETag` alone. On the local database with 100
  entries (SQLite, 2026-12-25, a machine that was doing other work at the same time) a full answer of the site
  feed took 38 to 60 ms and 146 kB, a 304 took 10 to 28 ms (medians of 20 or 40 answers; six runs for the full
  answer, four for the 304); both make one database query. Earlier the same day the same trial gave 33 to 38 ms
  and 5 to 8 ms. Replacing the characters XML does not allow costs about 2 ms of a full answer (38 and 39 ms with
  it, 36 and 37 ms without, 40 answers each, taken in turn in one process, twice). A 304 of a dossier feed makes 6
  queries (4 of them ask whether an editor prepared the dossier) and took 4 to 11 ms, a 304 of a topic feed 4
  queries. Before the first refresh run has ended a 304 of the site feed makes 3 queries.
  Answers carry `Cache-Control: public, max-age=3600`, so a cache in front of the site may keep a feed for an
  hour; the refresh runs once a night.
- A dossier an editor prepared is not offered as a feed on its pages (the refresh does not read it again); its feed
  address still answers and says so. A stored character that XML does not allow is written as U+FFFD in a feed
  instead of failing the answer (`docs/API.md`).
- A feed is only as fresh as the refresh. If the nightly run stops, the feeds stay valid and simply bring nothing
  new: the check-in monitor and the run rows on the review desk (see "Nightly refresh") are what tell you.
- When the wording of the entries is changed in the code, raise `WORDING` in `reader/feeds.py`, so that readers
  fetch the documents once more instead of being told that nothing changed.

## Nightly refresh

```
docker compose run --rm import refresh 56
```

One run asks the Chamber's site what changed in a legislature whose pages were read before (`import_legislature`),
loads it and records it. It makes at most `REFRESH_MAX_REQUESTS` requests (default 600, dossier pages and PDFs
together; at one request per five seconds that is about an hour) and then stops without an error; the next run goes
on where it stopped. In this order:

1. Texts an earlier run still owes: a main document or adopted text that a refresh saw listed and whose PDF was
   never obtained, because the limit was reached or the request failed. One whose request failed before goes behind
   those never asked for, the one that failed longest ago first. Five failed requests in a row here end this step
   only (the log line says "left"): the run goes on with point 2, so files that never answer cannot keep the new
   numbers and the open dossiers waiting; if the site answers nothing, the next five failures stop the run.
2. Numbers that are not stored: those at most 200 below the highest stored number (`--gap-window`; a number can be
   given before its page is online), then upward until 20 numbers in a row do not exist (`--stop-after-missing`).
   On 25 December 2026 this cost 25 requests for legislature 56.
3. Stored dossiers that are not final, the one asked for longest ago first. A page whose request failed, or that
   could not be read, was asked for too: it goes to the back of the queue like a page that was compared, so pages
   that fail every night cannot keep the others waiting. Final means: the page
   prints `VERWORPEN KAMER`, `INGETROKKEN KAMER` or `ZONDER VOORWERP KAMER` alone, or `AANGENOMEN KAMER` (alone, or
   with `AANGENOMEN SENAAT` or `BEEINDIGD SENAAT`) together with a date of publication in the Official Gazette.
   Everything else is asked for again, also a page without a status, an adopted resolution (it is never published
   in the Gazette) and a status that is not in this list. On 25 December 2026, 347 of the 1,961 dossiers of
   legislature 56 were final and 1,614 were not; at 575 pages a night every one of those is compared again within
   3 nights. The command prints this figure for a run that used its whole limit of requests; a run that was
   stopped earlier because the site was in trouble says instead that it did not go through the open dossiers.

A page that is the same as the stored copy adds nothing: no copy, no import run, only the time of the comparison,
which the dossier's overview shows ("found unchanged on"). A page that changed is stored and written exactly as a
page import writes it; the main document and the adopted texts it lists are then read as `import_texts` reads them,
and the versions found by software are rebuilt; a dossier that lists no adopted text (a bill still pending) has its
main document read in the same way when that document holds no text yet, so a new bill is searchable after the run
that found it (work item 19b; same limit of requests, a document the limit did not reach is owed under point 1;
a main document whose file is in the archive and could not be read is not read again when the page changes: it
keeps its review item, and `import_texts 56 --scope main` reads it again after the reader has changed);
after those, the amendment sheets it lists are read as
`import_amendments` reads them (a sheet the night's requests did not reach is read on a later night). Every difference between the dossier's stored records before and
after is recorded as a change with both values, and is shown on `/changes/`, `/changes/latest/` and the dossier's
overview. A dossier that has a case file is never asked for and never written. Reading stored pages again
(`reparse_pages`) and finding versions again (`find_versions`) record no change: nothing changed at the Chamber.

The count of changed paragraphs per dossier (`build_change_summary`, work item 19) is brought up to date for each
dossier right after the run wrote its page and texts, without a request, so a run that is stopped later leaves the
dossiers it wrote counted. What can still be missing is the count of the one dossier a run was writing when it was
interrupted or killed: the next run makes it before it asks for anything (it counts the dossiers written by runs
that did not complete since the last one that did, and a dossier whose count failed and whose review item is still
open). The refresh looks for that code instead of requiring it: a checkout without it records "not installed" in
the run and is otherwise the same.

### Installing the timer

`docs/deploy/parliamentgit-refresh.service` and `docs/deploy/parliamentgit-refresh.timer` start the command every
night at 02:30 plus a random delay of up to 45 minutes, and once after a start-up if the server was off at that
hour. **They are documentation until a server exists: nobody has installed or run them.** On the server:

```
sudo cp docs/deploy/parliamentgit-refresh.service docs/deploy/parliamentgit-refresh.timer /etc/systemd/system/
sudoedit /etc/systemd/system/parliamentgit-refresh.service   # set WorkingDirectory to the folder with docker-compose.yml and .env
sudo systemctl daemon-reload
sudo systemctl start parliamentgit-refresh.service           # one run by hand first; watch it with journalctl -fu parliamentgit-refresh.service
sudo systemctl enable --now parliamentgit-refresh.timer
systemctl list-timers parliamentgit-refresh.timer            # shows the next start
```

Run `import_legislature`, `import_texts` and `find_versions` for the legislature before the first refresh: the
refresh refuses a legislature of which no dossier is stored, and it only follows what is there. Do not run the
refresh while one of those commands is running: each keeps the pause of five seconds for itself, so two at once
ask the site twice as often as its `robots.txt` allows. Two refresh runs cannot overlap (see below).

### Reading a run that failed

The command ends with an error, and the unit shows as failed (`systemctl status parliamentgit-refresh.service`),
when a step failed, when the fetching was stopped because the site is in trouble, or when another run is still
open. A failed step never stops the run: that dossier or document is left as it was, the copy that was fetched is
kept, and the run goes on with the next one. Where to look:

- The review desk, "Refresh runs" (`/review/sources/refreshrun/`): one row per run with its start and end, the
  requests made, the counts per step, why it stopped early, and under "problems" one entry per failed step with the
  dossier or document and the reason. A row without an end is running, or was killed. "Completed" is yes for a
  run that went through its steps to their end, also when the limit of requests or trouble at the site stopped the
  fetching; it is no for a run that was interrupted, ended on an error or was closed by an operator.
  `/changes/latest/` tells readers that such a run did not finish.
- The review desk, "Review items": one open item per failed step, closed by a later run in which the step succeeds.
  `refresh-page`: the parser refuses the page (a parser gap; the saved copy is the evidence to extend the parser
  with), the records written did not match what was parsed and the write was undone, or the code that handles the
  dossier raised an error nobody foresaw (the message names it: a fault to repair in the code). `refresh-fetch`:
  the request failed. In both cases the dossier is asked for again when its turn comes, after the open dossiers
  that were asked for longer ago: within the number of nights the command prints, not the next night.
  `refresh-text`: a PDF could not be read (a scan, or the site answered with something else) or could not be
  obtained; one that was obtained is not asked for again, `import_texts 56 --refetch-unreadable` does that.
  `refresh-summary`: the count of changed paragraphs failed for that dossier; every later run tries it again,
  until it succeeds or the item is resolved or dismissed on the desk.
  An item for a number that is not stored yet has no dossier; its key is the dossier code. These items report a
  failed step, not a point an editor must read: they are listed on the review desk only, and are left out of the
  dossier's public data (`/api/v1/dossiers/<code>/`), of the check before a release and of the release itself.
- The journal (`journalctl -u parliamentgit-refresh.service`): the summary the command prints and one line for each
  failed step.
- The `bulk` volume, `56K-refresh-<time>.jsonl`: one line for every number, page and document the run handled.

Five failed requests in a row, or ten pages in a row that are not readable dossier pages, stop the fetching for
that run (`--stop-after-failures`, `--stop-after-unreadable`): the site is down, blocks the requests, or changed its
layout. Look at one of the saved copies before the next night. The pages that failed go to the back of the queue,
so the next night starts with other dossiers. Stored pages that fail every night (a dossier that was withdrawn from
the site, a layout the parser refuses) stay together in the queue: when their turn comes again, five or ten of them
end that one run early, and the night after goes on with the dossiers behind them. Until the cause is repaired
this costs part of one night in each round and an error on that night, never the round itself.

A run that was interrupted (Ctrl-C, `docker stop`, the unit's timeout) or that ended on an error needs no repair by
hand: what it wrote stays, the pages it did not reach are asked for by the next runs, and the next run first makes
the counts of changed paragraphs it left. `build_change_summary 56` does the same at once, without a request.

### Clearing a lock that a killed run left

One refresh runs at a time, for all legislatures: the run's row without an end is the lock, and the database
refuses a second one. A run that is stopped (Ctrl-C, `docker stop`, the unit's timeout) closes its row itself and
says it was interrupted. A run whose process was killed outright, or whose server lost power, leaves its row open.
Every later run then ends at once with "another refresh run is open", the start of that run and its last sign of
life (written after every dossier), makes no request, and reports a failure to the check-in monitor. Nothing closes
such a row by itself. When you are sure no refresh is running (`docker ps` shows no `import` container):

```
docker compose run --rm import refresh 56 --clear-stale-lock
```

This closes the open row with a note that an operator did so, and makes no request. It refuses while the open run
gave a sign of life in the last ten minutes. What that run had written stays; the next run goes on from there.

### Check-in monitor

A failed run is visible on the review desk only to someone who looks. To be told, give the run a check-in address
of a monitoring service of the "dead man's switch" kind (it alerts when an expected check-in does not come, or when
a failure is reported): set `REFRESH_CHECKIN_URL` in `.env` to the address the service gives for this job. The
command then requests `<address>/start` when it begins, and `<address>` after a run without failure or
`<address>/fail` otherwise (also when the lock stops it). Set the service to expect one check-in a day with a few
hours of grace. No such service has been chosen and no check-in has been sent to a real one yet.

- The address must be `https://`, on the default port, without a user name, password or query, and its host must
  not be one the sources are fetched from, nor a name under one (`www.dekamer.be.` with a closing dot and
  `data.dekamer.be` are refused like `www.dekamer.be`); any other value stops startup and names the setting.
- The request carries nothing about the run, the site or the operator: a GET with a fixed client name, no body. The
  service learns the server's network address and the times, and whatever is in the address it issued.
- It goes through a client of its own (`sources/checkin.py`), not through the fetcher of the sources: ten seconds
  at most, no redirect followed. A check-in that fails is written to the error output and changes neither the run
  nor its exit status.
- Empty (the default): nothing is sent.

Not covered by the refresh: plenary sittings held since the last run (roll calls are read from a case file),
backups (see "What to back up"). The feeds (see "Feeds" under "Data for reuse") read what the refresh records and
need no step of their own. The refresh does not send conditional requests: every
comparison downloads the page.

## Front-end file

`reader/static/reader/island/compare-island.js` is built from `frontend/` and committed, so the image needs no
Node. To change it: `cd frontend && npm ci && npm run build && npm test`, then commit the built file.

## Known gaps

- Importing, checking and publishing inside the containers, and the public profile, have not been executed (see the first paragraph).
- No rate limiting or caching layer in front of the JSON interface and the CSV downloads; a slow or repeated
  download holds one of the eight threads of the web service for as long as it lasts (see "Data for reuse").
- The threaded web workers and a download slower than 30 seconds have not been tried against a running container
  (see "Data for reuse" for the command to try).
- The page that restores a comparison with a selected change takes 2.8 to 3.5 seconds for the dossier with the most
  versions (56K909, 7 versions; local database, 2026-12-25) and under 0.2 seconds for the two cases. Of 632 such
  pages tried, five took over 2 seconds. The time goes into following the paragraph through every version, which
  the change detail has done since work item 11.
- The code has no licence file. The licence of the data (CC BY 4.0, `LICENSE-DATA.md`) does not cover it.
- The feeds have been read by the standard XML parser in the tests and on the local database only: no feed reader
  and no feed validator has been pointed at them, and no change recorded by a real refresh has been in one yet.
  They have no paging: a change older than the newest 100 of its feed is on `/changes/` only.
- The references of the "cite" controls build this site's address from the request (limited by
  `DJANGO_ALLOWED_HOSTS`), not from `SITE_URL`.
- The report form has one limit for the whole site (`REPORTS_PER_HOUR`, counting reports no editor has settled). One
  sender can fill it and close the form for an hour at a time until an editor marks the junk. A limit per sender
  would have to be set in the proxy, which must then not keep addresses.
- Releases are protected in application code only; there is no database trigger for them yet.
- The nightly refresh has run only by hand on the authoring machine (one trial of 20 requests on SQLite, 25 December
  2026). The systemd unit and timer in `docs/deploy/` have never been installed, the command has not run inside
  the container or on PostgreSQL outside the automatic tests, and no check-in monitor is chosen
  (`REFRESH_CHECKIN_URL` is empty).
- No log shipping or automatic backups are configured.
