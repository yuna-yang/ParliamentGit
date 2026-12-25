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
| `web` | Django under gunicorn, port 8000, reads the evidence archive read-only |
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
A CSV file is sent row by row and keeps one of the two web workers busy until the reader has it. Measured on the
local database on 2026-12-25 (SQLite, 1,963 dossiers): the largest whole-table file (documents, 5,304 rows, 2.2 MB)
took up to 1 second and the largest per-dossier paragraphs file (56K714, 121,511 rows, 29 MB) up to 4 seconds, against a
worker limit of 30 seconds (`--timeout 30` in the `Dockerfile`). The paragraphs of the whole collection (1,164,686
rows, 411 MB, 38 seconds) are not offered as one file for that reason. When a file comes near the limit, write the
files with a command instead of streaming them (noted in `releases/downloads.py`).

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
  download holds a web worker (see "Data for reuse").
- The licence of the site's own compilation of the data is not chosen yet (`DATA_LICENCE_NAME` is empty).
- The report form has one limit for the whole site (`REPORTS_PER_HOUR`, counting reports no editor has settled). One
  sender can fill it and close the form for an hour at a time until an editor marks the junk. A limit per sender
  would have to be set in the proxy, which must then not keep addresses.
- Releases are protected in application code only; there is no database trigger for them yet.
- No monitoring, log shipping or automatic backups are configured.
