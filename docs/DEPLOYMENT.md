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
   `DJANGO_CSRF_TRUSTED_ORIGINS` for your host, `SITE_ADDRESS=your.host`, and a database password of your own in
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

### The search index

`/search/` searches the Dutch titles and the stored paragraphs. On PostgreSQL it reads an index that `migrate` creates
empty (table `legislation_blocksearch` with a GIN index; the migration does not touch the table of text blocks, so it
takes no time and locks nothing). The index is filled by a command that makes no request:

```
docker compose run --rm import build_search_index
```

Run it once after the `migrate` of the upgrade that brings the search. It indexes one document text per transaction,
prints its progress every 50 documents (`--every N`), and can be stopped and run again: it goes on with the texts not
yet indexed. A text stored afterwards by `import_texts` or by the import of a case is indexed in the same transaction,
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
other code is not shown. Until it has run, the dossier says that its paragraphs have not been counted yet. It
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

The terms on `/downloads/` name the licence of the site's own compilation from two optional settings:
`DATA_LICENCE_NAME` (for example `CC BY 4.0`) and `DATA_LICENCE_URL` (an `https://` address). While the name is
empty the page says "licence not yet chosen by the publisher". An address without a name, or one that is not
`https://`, stops startup. Restart the web service after changing them.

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
- The licence of the site's own compilation of the data is not chosen yet (`DATA_LICENCE_NAME` is empty).
- The report form has one limit for the whole site (`REPORTS_PER_HOUR`, counting reports no editor has settled). One
  sender can fill it and close the form for an hour at a time until an editor marks the junk. A limit per sender
  would have to be set in the proxy, which must then not keep addresses.
- Releases are protected in application code only; there is no database trigger for them yet.
- No monitoring, log shipping or automatic backups are configured.
