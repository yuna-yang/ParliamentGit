# Deployment notes

Status on 1 January 2027: **the site has never been deployed.** On the authoring machine the application has run
with SQLite and Django's development server, and for work item 21 also in public mode behind the proxy (Caddy, TLS
with its own certificate) and on a scratch PostgreSQL 16.2. No container has been started there: the machine has no
Docker. The automatic checks on GitHub ran and passed on 24 December 2026: migrations and all tests on PostgreSQL
16 (including the trigger that protects source snapshots), the deployment checks in public mode, the build of the
front-end file, and the container image built and started with compose until `/healthz` answered. Work item 21
added the production stack, the backup and restore scripts, the readiness check and a smoke test. Since then the
automatic checks also start the production stack on GitHub's machine, with the proxy's own certificate and without
data, and it passes the smoke test over TLS (20 checks; run 53056398197, 31 December 2026). Everything a first
deployment needs except the owner's choices is in "First deployment on a server"; day-to-day running is in
`docs/OPERATIONS.md`. Record what you verify in `README.md` under "Verified".

## What runs

| Part | What it is |
|---|---|
| `web` | Django under gunicorn (2 worker processes of 4 threads each), port 8000, reads the evidence archive read-only; serves the static files itself (WhiteNoise) |
| `db` | PostgreSQL 16 |
| `migrate` | one-shot: applies migrations, then exits. It is also the service that builds the image |
| `import` (profile `tools`) | one-shot commands that write: import a case, check it, publish a release, read a legislature's pages and texts |
| `proxy` (`docker-compose.prod.yml` only) | Caddy; obtains and renews the certificate, terminates TLS, forwards to `web` |

Two stack files: `docker-compose.yml` is the local one (a trial on one machine, port 8000 on the machine itself, a
fixed database password, no proxy); `docker-compose.prod.yml` is the one for a server (the proxy on ports 80 and
443 and nothing else published, the database password from `.env`, restart after a failure or a reboot, logs to
the server's journal). A server selects the second with `COMPOSE_FILE=docker-compose.prod.yml` in `.env`, so the
commands in this document are the same for both.

`web`, `migrate` and `import` run one image, `parliamentgit-app`. `docker compose up -d --build --wait` builds it
(through `migrate`, which every start runs first), so after an update the site and the tool container run the same
code. With an image per service the tool container kept the code of the day it was first built, because `up` does
not start it and so did not rebuild it: the nightly refresh and `deploy_check` would have run an old version on a
database the new one had already changed (found in review on 26 December 2026). The automatic checks on GitHub add a
file, update, and ask the tool container for it: it has the file. The name is asked of no registry (`pull_policy: never`).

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

## First deployment on a server

**Nobody has done this yet.** No server, domain name or storage for backups has been chosen (work item 21 prepared
everything else). The steps below were written from the official documentation of Docker, Caddy, restic and
systemd, read on 25 December 2026, and each part was run as far as a laptop without Docker allows; "What was run
and what was not" at the end of this section says exactly how far. Where a step shows an expected answer, "seen"
means the answer was produced by the same command on the authoring machine and "expected" means it is what the
documentation says. Correct this section when you do it for real, and record the day in `README.md` under
"Verified".

**The site opens to the public in step 10 and not before.** Until then only the database runs. `docker compose up`
without the name of a service starts the application and the proxy too, and that opens the site: before step 10 use
it only as the steps write it (`docker compose up -d --wait db`). Commands that start with `docker compose run --rm
import` start the database when it is not running and apply waiting migrations; nothing they start answers readers.

The reference system is Debian 13 ("trixie"): Docker supports it and its packages hold restic 0.18. The backup
script needs restic 0.17 or later and refuses to run with an older one. `wetten.example` stands for the domain
name, `deploy` for the account, `/opt/parliamentgit` for the folder.

### 0. What the owner brings

| What | Used for | Where it goes |
|---|---|---|
| A server with a public address (Debian 13, an SSD, not a hard disk: the search reads much; 40 GB of disk is enough for years, see `docs/OPERATIONS.md`, "Disk") | everything | steps 1 to 4 |
| A domain name whose A record (and AAAA record, if the server has an IPv6 address) points at the server | the address of the site and its certificate | `SITE_URL` |
| A bucket at an S3-compatible storage service, **not with the same provider as the server**, and a key that may read and write that bucket only | the backups | `/etc/parliamentgit/backup.env` |
| An address the Chamber's operators can write to | sent with every request to the Chamber's site | `SOURCE_CONTACT` |
| An account at a check-in monitor (a service that warns when an expected signal does not come) with two checks, one a day each | being told that the refresh or the backup failed or stopped | `REFRESH_CHECKIN_URL`, `BACKUP_CHECKIN_URL` |

### 1. An account, and Docker

As root on the new server:

```
adduser deploy
usermod -aG sudo deploy
```

Install Docker Engine and the Compose plugin from Docker's own package repository, as
<https://docs.docker.com/engine/install/debian/> describes under "Install using the apt repository" (the packages
are `docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin`). Then:

```
sudo usermod -aG docker deploy        # then log out and in again as deploy
sudo apt install git curl             # step 3 fetches the code with git; the smoke test and the backup's check-in use curl
```

An account in the `docker` group can do on the server whatever root can. Use it for this site only. A new Debian
server does not always have git, and Docker's instructions install curl only as part of their own steps (expected
from Debian's and Docker's documentation; not tried on a server).

| Check | Answer |
|---|---|
| `id deploy` | expected: a line that lists the groups `sudo` and `docker` |
| `git --version` and `curl --version \| head -n 1` | expected: two version lines |
| `docker --version` and `docker compose version` | expected: two version lines; `docker compose` must exist (the older `docker-compose` with a hyphen does not do) |
| `docker run --rm hello-world` | expected: a text that starts with `Hello from Docker!` |

### 2. Logs are kept for 14 days

The containers write their logs to the server's journal, and the journal is told to delete what is older than 14
days (the period decided in `docs/DEVELOPMENT-PLAN.md`, section 7.3). Do this before the first start:

```
sudo install -D -m 0644 docs/deploy/journald-parliamentgit.conf /etc/systemd/journald.conf.d/parliamentgit.conf
sudo systemctl restart systemd-journald
```

(run it from the checkout of step 3, or copy the file by hand first).

| Check | Answer |
|---|---|
| `systemd-analyze cat-config systemd/journald.conf \| grep -E '^Max(RetentionSec\|FileSec)'` | expected: two lines, `MaxRetentionSec=14day` and `MaxFileSec=1day`. The `^` matters: without it the command also prints the commented defaults of the main file (`#MaxRetentionSec=0`, `#MaxFileSec=1month`), which are not in force |

The journal deletes whole files, so a line can live up to one day longer than 14 days. The proxy writes no access
log, and the lines it does write are stripped of the reader's address and headers. Seen on the laptop on 26
December 2026: with the application stopped the proxy answered `502` with its own short text and wrote no line
about the request; with Caddy's debug level switched on for the trial, the 62 lines it wrote about that one request
held the method, host and path and neither an address, the name of the client nor a cookie, where the same trial
without the rule held the address in every one of them. Leave the debug level off on a server: one of its lines
(the event of a TLS handshake) carries the address in a place the rule does not reach. The application's own
access log holds time, request and status.

### 3. The code and the settings

```
sudo mkdir /opt/parliamentgit && sudo chown deploy: /opt/parliamentgit
git clone <address of this repository> /opt/parliamentgit
cd /opt/parliamentgit
cp .env.example .env && chmod 600 .env
mkdir -p var/inbox                   # files are handed to the import container here (step 5)
```

Make `var/inbox` now, as `deploy`: if it is missing when the `import` container first runs, Docker creates it as
root and the copy of step 5 is refused (expected from Docker's documentation of bind mounts; not tried).

Then edit `.env`. Every setting is explained in `.env.example`; a server changes these:

| Setting | Value on the server |
|---|---|
| `COMPOSE_FILE` | `docker-compose.prod.yml`: every `docker compose` command in this folder then uses the production stack |
| `POSTGRES_PASSWORD` | the output of `openssl rand -hex 24`; written here and nowhere else |
| `DJANGO_SECRET_KEY` | the output of `openssl rand -hex 32` |
| `DJANGO_HTTPS` | `1` |
| `DJANGO_DEBUG` | `0` |
| `SITE_URL` | `https://wetten.example`: the address readers use, with nothing after the host |
| `DJANGO_ALLOWED_HOSTS` | `wetten.example` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://wetten.example` |
| `DJANGO_HSTS_SECONDS` | leave it out at first (one hour); `31536000` once the site has run for some weeks under its final name |
| `SOURCE_CONTACT` | **the owner's choice, not made yet.** An address the Chamber's operators can write to. While it is empty the site fetches without a contact address, as it does today, and `deploy_check` prints a note |
| `REFRESH_CHECKIN_URL` | the address the monitor gave for the refresh (step 9); empty until then |
| `SITE_CONTACT` | name and address of the person who answers for the site, shown to every reader on `/about/` and at the report form; empty keeps the form closed and names nobody |
| `DATA_LICENCE_NAME`, `DATA_LICENCE_URL` | leave as they are (CC BY 4.0) unless another licence was chosen |
| `DATABASE_URL` | ignored by the production stack (it builds the address from `POSTGRES_PASSWORD`); leave the line |
| `REFRESH_MAX_REQUESTS`, `DEPLOY_CHECK_REFRESH_DAYS`, `REPORTS_PER_HOUR`, `REPORT_CONTACT_DAYS`, `REPORT_KEEP_DAYS`, `HTTP_PORT`, `HTTPS_PORT`, `LOG_DRIVER` | leave out: the defaults are the decided values |

| Check | Answer |
|---|---|
| `docker compose config --quiet` | seen: no output and exit status 0 with the settings above. Seen without `POSTGRES_PASSWORD`: `required variable POSTGRES_PASSWORD is missing a value: set POSTGRES_PASSWORD in .env`; the same for `SITE_URL` |
| `docker compose config --services` | seen: `db migrate web proxy` |

### 4. First start: the database only

```
docker compose build                      # the image of the application; the first time it takes some minutes (not measured)
docker compose up -d --wait db            # the database, and nothing else
docker compose run --rm migrate           # the tables
docker compose run --rm import createsuperuser      # the editor's account for the review desk; it is not moved from the laptop
```

Nothing answers on ports 80 and 443 yet: the application and the proxy are not started before step 10, so nobody
sees an empty or half-loaded site.

| Check | Answer |
|---|---|
| `docker compose ps --services` | `db` and nothing else. The automatic checks on GitHub run the first three commands and this one on the production stack |
| `sudo ss -tlnp \| grep -E ':(80\|443\|5432\|8000) '` | expected: no line |

### 5. Bringing the data over

The laptop holds what was fetched from the Chamber over many hours. Two routes were tried on 25 December 2026 on
the local copy (1,963 dossiers, 5,304 documents listed, 3,240 stored copies, 1,270 texts with 1,170,291 paragraphs)
and a scratch PostgreSQL 16.2 on the same laptop. In both, the stored copies are not fetched again: the archive
folder is copied.

| | Route A: move the whole database | Route B: move it without the paragraphs, read the texts again |
|---|---|---|
| What travels | one file of 167 MB with all 1,208,606 rows of 29 tables, and the archive folder | one file of 99 MB with 37,045 rows (everything except the texts, their paragraphs and the search index), and the archive folder |
| Writing the file (laptop) | 233 s | 65 s |
| Loading it into PostgreSQL | 1,951 s (33 minutes; the laptop was doing other work at the time) | 95 s |
| After it | search index: 132 s | reading the texts again from the archived PDFs: 654 s for a slice of 40 adopted dossiers (127 documents, 132,710 paragraphs) while the load of route A was running; at that pace about 1.8 hours for the 1,270 texts. **Not run in full.** The command ended with its usual error for one document of 645 pages, over the reader's limit of 600. Then the search index |
| Result compared with the local copy | every table has the same number of rows (29 tables, 1,208,606 rows) | the 127 documents of the slice have the same paragraphs in the same order (number, anchor, page, language, role and text). Tables that point at paragraphs by number were not compared |
| Requests to the Chamber | none | none in the trial (every outside connection was refused and nothing failed); on a server a PDF missing from the archive is asked for |
| Steps on the server | 2 commands | a command per kind of text (main documents and adopted texts, then the amendment sheets), then the versions and counts again |

**Use route A.** It is an exact copy, it was run in full, and it needs no judgement on the server. Route B saves
half an hour of loading and costs two hours of reading and a comparison nobody has made. Fetching everything again
from the Chamber is a third route and the worst one: 5,274 listed PDFs at one request per five seconds are more
than seven hours of requests the Chamber's site need not answer twice.

Route A was rehearsed again on 1 January 2027 with the whole of legislature 56 (code of main at `835043f`, 1,963
dossiers, 4,113 texts with 1,797,472 paragraphs), on the same laptop, into a PostgreSQL 16.2 on an external hard disk:

| | 1 January 2027 |
|---|---|
| What travels | `data.jsonl.gz`, 378 MB, 2,258,082 rows; and the archive, 6,277 files of 1.70 GB, of which the database names 6,260 (each read whole: none missing, none altered) |
| Writing the file (laptop) | 459 s. It took 2.0 GB of memory for a short time: run nothing else beside it |
| Loading it | 3,617 s (one hour), all or nothing. With PostgreSQL it took less than 0.3 GB of memory |
| Search index | 625 s, 1,582,846 paragraphs |
| Database | 1,171 MB after loading, 1,733 MB with the search index |
| Result | every table has the same rows with the same values. Times keep milliseconds only, because the file's format cuts the rest. 182 pages, files and JSON answers asked of both databases are the same but for those times and the order of names inside 34 JSON answers |
| The site on it, in public mode behind TLS | the smoke test passed (24 checks with a dossier and a legislature); `deploy_check` refused for two reasons only, no completed refresh and no check-in address, which steps 7 and 9 provide |

**The server needs an SSD and memory for the search.** A search for a common word reads up to 250 MB of the database. On
that hard disk, which gave 1 to 9 MB a second, such a search took 20 to 71 seconds when its part was not in memory, and mostly
0.2 to 0.9 seconds when it was. Not measured on an SSD with this amount of data: step 6 times it on the server before the site opens.

Known limit: the 10 texts of the two sample dossiers of legislature 55 were read by the first version of the text
reader (`pdftext-0.1`) and travel as they are; no step here reads them again.

Route A, on the laptop (Git Bash; `PYTHONUTF8=1` is needed on Windows, without it the command stops after some
seconds with a `charmap` error):

```
mkdir -p var/move
PYTHONUTF8=1 uv run python manage.py dumpdata --format jsonl \
    --exclude contenttypes --exclude auth --exclude admin --exclude sessions -o var/move/data.jsonl.gz
tar -cf var/move/archive.tar -C var/archive .
scp var/move/data.jsonl.gz var/move/archive.tar deploy@wetten.example:/opt/parliamentgit/var/inbox/
```

The command writes the database that `DATABASE_URL` names, so name the checked copy, and run it with the code that
will run on the server: the file fits the tables of that code only.

Accounts and sessions are left out on purpose: no password travels, and no table of the site refers to an account.
Do not run a fetch on the laptop between writing the file and copying the archive, so that the two belong together.

On the server (`var/inbox`, made in step 3, is visible inside the `import` container, read-only):

```
docker compose run --rm import loaddata /app/var/inbox/data.jsonl.gz
docker compose run --rm --entrypoint sh import -c 'tar -xf /app/var/inbox/archive.tar -C /app/var/archive --skip-old-files'
sudo docs/deploy/restore.sh verify-archive
docker compose run --rm import build_search_index
docker compose run --rm import build_change_summary 56
docker compose run --rm import coverage 56
docker compose run --rm import cross_check 56          # optional, see below the table
rm var/inbox/data.jsonl.gz var/inbox/archive.tar
```

| Check | Answer |
|---|---|
| `loaddata` | seen on 1 January 2027: `Installed 2258082 object(s) from 1 fixture(s)` (the number is that of the day; `dumpdata` does not print it) |
| the `tar` line | not run in a container. It writes through the application's own account, so the files belong to it, and it never replaces a file that is already there |
| `verify-archive` | seen (on a restored copy, 26 December): `5582 files in …, each with the SHA-256 digest it is named after`; a file that was altered is named and the command fails |
| `build_search_index` | seen: `done: 4113 documents, 1582846 paragraphs indexed; not in the index: 0` |
| `build_change_summary 56` | seen: `369 dossier(s) with two or more versions: 0 row(s) written, 738 already current, 0 not counted` (the counts came with the data) |
| `coverage 56` | seen: 369 comparisons, 369 with counts in Dutch and in French, 0 waiting |
| `cross_check 56` | after route A only the 612 rows of change-counts are computed again, once: they name the time of each count, and the file cuts it to milliseconds (seen for 56K0714 on 1 January 2027: 2 of 2 rows, every other row `already current`). Not run in a container, and on PostgreSQL for one dossier only (`cross_check 56 --dossier 56K0714` on the scratch PostgreSQL, 26 December: 10 rows computed in 10 seconds, a second run 1 second with every row `already current`). The whole legislature was run on a copy of the local SQLite database (work item 29, README, "Verified"): 10 minutes 11 seconds on 26 December, and 5 seconds when nothing is left to compute. It prints one line per check with the numbers compared, agreeing and disagreeing, then the rows not comparable per reason class in brackets and the rows whose sources differ (`; the sources differ: N`); the page-rules line has no such count, because a check with one source cannot have two. After an upgrade that changes a check's rules version every row of that check is computed again once (fix item PREP-1 changed all of them: see README, "Verified") |

`cross_check 56` (work item 29) is optional and makes no request: it answers each extraction step again by other
program methods from the stored rows and the PDFs in the archive, and stores the answers for `/checks/56/` and for
the line on the dossier and comparison pages. Without it that line says of each version found by software "not
cross-checked since this version was last stored" and `/checks/56/` lists nothing; a
disagreement it finds is a result to read, not a failure of the deployment, and `deploy_check` does not ask
whether it ran. If it ran on the laptop before the file was written, its rows travel in the file (the 29 tables
and 1,208,606 rows above were counted before that command existed) and a run on the server only computes what is
missing. The nightly refresh does not run it: a text stored later is shown as not cross-checked until the command
is run again.

Since fix item PDF-7 (second reading `pdfium-text-0.2`, rules `text-rules-0.2`, heading counter `heading-count-0.2`)
every pdf-text and amendment-numbers row is out of date once and is computed again by the next `cross_check 56`. The
second reading now renders, in colour at 72 dpi and twice, each page that holds a clipped or near-white letter, and
asks PDFium about every character: pdf-text takes about 0.05 to 0.12 s a page, depending on what else the machine does
(11,929 pages of 235 documents in 626 s, and in a run that also compared 89 amendment sheets 1,427 s; 7,891 pages of 110
documents in 469 s; by the command's own count on work copies, summed over runs with `--dossier`; more than ten times the
time before; 56K1620001, 579 pages, 27.5 s against 2.6 s in an earlier run), so all of legislature 56 (88,666 stored
pages) takes about one and a quarter to three hours, once. A page is rendered in memory and nothing is written to disk.

Fix item PDF-8 (rules `text-rules-0.3`, bookmarks `bookmarks-0.2` and `bookmark-parts-0.2`) makes every pdf-text,
version-bounds and document-parts row out of date once more. Only a text that leaves out a second copy
is compared otherwise than before: PDFium's words of its two halves are compared first, which took 0.7 s on 56K1538001
(328 pages; reading the file with PDFium, 21 s, is what the check did before too).

Fix items PDF-9 to PDF-19 (`pdftext-0.10`, `pdfium-text-0.3`, `text-rules-0.4`; on `pdf-series-2` until the whole series
merges) make every stored PDF text and every pdf-text row out of date once: run `import_texts 56` and `import_reports
56`, then `cross_check 56 --check pdf-text`. PDF-19 comes with a migration (`legislation` 0017, the role of a footnote;
it changes no row), and the XML of a document names its footnotes from version `document-4` on; the two imports above
build it again.

Fix item HDG-1 (heading counter `heading-count-0.3`, rules `sheets-rules-0.2`) makes every amendment-numbers row out of
date once: run `cross_check 56 --check amendment-numbers` after `import_amendments 56`. It reads the 804 PDFs again.

Fix item HDG-2 (heading counter `heading-count-0.4`) makes them out of date once more; the same command, after PDF-9 to
PDF-19. Until it has run on the final database, five rows (56K0743003, 56K1113003, 56K1550002, 56K1907002, 56K1912005)
show on the site and in the exports a heading with the sign U+FFFC in it.

Fix item SIG-1 (`signatories-0.2`, `signatories-rules-0.2`, `sheets-rules-0.3`) makes the rows of both checks of the
amendment sheets out of date once: run `cross_check 56 --check sheet-signatories --check amendment-numbers` after
`match_names 56`. The first took 8 s for 804 sheets, the second reads the PDFs again (787 s on a work copy).

Fix item BND-2 (shared wording `alignment-0.2`) makes every version-bounds row out of date once: run
`cross_check 56 --check version-bounds` (1,240 documents, 151 s on a work copy). No version is found or stored again.

Fix item BND-6a (`stagefinder-0.4`, migration `legislation.0015_text_part`) needs `migrate`, then `find_versions 56`,
`build_change_summary 56`, `read_discussion 56`, `build_search_index` and `cross_check 56 --check version-bounds --check
change-counts --check document-parts` (7 minutes on a work copy, without the search index).

Fix item PRT-1 (`sections-0.5`, `parts-rules-0.2`) needs `read_discussion 56`, then `cross_check 56 --check document-parts`.
Where BND-6a is not yet deployed, one `read_discussion 56` serves both.

Fix item BND-3 (`alignment-0.3`, `bounds-rules-0.2`) has no migration and needs `cross_check 56 --check version-bounds`
(1,240 documents, about 2 to 3 minutes on a work copy).

Fix item BND-4 (`article-run-0.2`, `alignment-0.4`, `bounds-rules-0.3`) has no migration and needs the same command; one
run serves both.

Fix item CNT-1 (`diff-0.4`, `summary-0.4`) hides the stored counts until they are made again: `build_change_summary 56`,
`read_discussion 56`, `cross_check 56 --check change-counts` (13 minutes on a busy work computer). No migration.
Deploy it together with CNT-2 when both are there: until then the longest comparison pages take seconds longer.

Fix item BND-5 (`article-run-0.3`, `alignment-0.5`, `bookmarks-0.3`, `bounds-rules-0.4`) has no migration and needs the same
command; one run serves all three.

Fix item CNT-2 (`diff-0.5`, `summary-0.5`, `discussed-0.4`) adds a column (`legislation.0016_change_summary_moved`): run
`migrate`, then `build_change_summary 56`, `read_discussion 56` and `cross_check 56 --check change-counts`. Done for CNT-1
and CNT-2 together these three run once.

Fix item CNT-3 (`second-count-0.2`, `counts-rules-0.3`) has no migration and needs `cross_check 56 --check change-counts`
(588 comparisons, about 90 seconds).

Fix item AMD-6 (`amendments-0.8`, `signatories-0.3`, `signatories-rules-0.3`) has no migration. Run `import_amendments 56`
(with `--archive-only` it makes no request), `match_names 56` and `cross_check 56 --check amendment-numbers --check
sheet-signatories`. The API and `amendments.csv` get the field `incomplete`.

Fix items AMD-7 (`amendments-0.9`) and AMD-8 (`amendments-0.10`) have no migration and need the same commands as AMD-6; one
run serves both.

Fix item BND-6b (`stagefinder-0.5`, `article-run-0.4`, `alignment-0.6`, `bounds-rules-0.5`) has no migration. Run
`find_versions 56`, `build_change_summary 56`, `read_discussion 56`, `build_search_index` and `cross_check 56 --check version-bounds
--check change-counts --check document-parts` (10 minutes on a work copy, without the search index).

Fix item BND-7 (`stagefinder-0.6`, `article-run-0.5`, `alignment-0.7`, `bounds-rules-0.6`) has no migration and needs the same
commands as BND-6b; one run serves both.

Fix item BND-8 (`stagefinder-0.7`, `article-run-0.6`, `alignment-0.8`, `request-run-0.1`, `bounds-rules-0.7`) has no
migration and needs the same commands as BND-6b; one run serves all.

Fix item CNT-4 (`diff-0.6`, `summary-0.6`, `second-count-0.3`, `counts-rules-0.4`) has no migration. It needs texts read by
`pdftext-0.10`, which know footnotes: after the imports of the PDF items above, run `find_versions 56`, `build_change_summary 56`,
`read_discussion 56` and `cross_check 56 --check change-counts`.

Route B differs in the first command on the laptop (add `--exclude legislation.DocumentText --exclude
legislation.TextBlock --exclude legislation.BlockSearch`) and on the server replaces `build_search_index` by
`import_texts 56`, `import_texts 56 --scope main`, `import_amendments 56`, `find_versions 56`,
`build_search_index` and `build_change_summary 56`, as "Reading a whole legislature" describes them.

The amendment sheets need no step of their own after route A: the sheets read on the laptop travel in the file,
their PDFs in the archive. Before the first refresh, ask what is still open; this prints a plan and requests
nothing:

```
docker compose run --rm import import_amendments 56 --dry-run
```

| Check | Answer |
|---|---|
| the plan | seen (local copy, 26 December 2026, 7 seconds): `amendment sheets listed: 807`, `up to date: 20`, `to read from a copy in the archive, no request unless that copy is not a PDF: 0`, `to ask of the site: 784, about 91 min 28 s at one request per 5 s`, `dry run: nothing was requested and nothing was written` |

A sheet whose PDF is in the copied archive is read from there without a request. The line `to ask of the site`
is the number of requests to the Chamber the command would make without `--dry-run`: run that on the laptop
before the move, or leave it to a quiet hour on the server ("Reading the amendment sheets"), never while a refresh
runs.

The votes of the plenary (work item 25) need no step of their own after route A either: the sittings read on the
laptop travel in the file, their reports in the archive. This step is optional, and the site works without it
(a dossier's Votes page then shows the roll calls of case files only, and `/sittings/56/` answers "not found" while
no sitting is stored). To see what is still open, without a request:

```
docker compose run --rm import import_votes 56 --dry-run
```

| Check | Answer |
|---|---|
| the plan | seen (copy of the local database, 26 December 2026, SQLite, not in a container): `sittings listed in the range, by the list as stored on 2026-12-26 03:49 UTC: 159`, `up to date: 15; to read from a copy in the archive, no request: 0`, `to ask of the site: 1 list and 143 report(s), about 16 min 46 s at one request per 5 s`, `votes stored as not read in the range: 2; a run ends with an error while a vote is not read or a file is refused`, `dry run: nothing was requested and nothing was written` |

The line `to ask of the site` is the number of requests to the Chamber that `import_votes 56` would make: about 17
minutes for the 143 reports of legislature 56 that are not stored. **That run has not been made anywhere**; only 15
reports were read, as a trial. Run it on the laptop before the move, or in a quiet hour on the server ("Reading the
votes of the plenary"), never while a refresh runs.

### 6. Is it ready?

```
docker compose run --rm import deploy_check
```

The command runs Django's own deployment checks and adds the site's: public mode, the site's name among the
allowed hosts, the database, the migrations, the data, the archive (every stored copy the database names must have
its file; of the five oldest and the five newest the content is read and compared with the digest), the search
index, the counts of changed paragraphs, the last refresh and the check-in address. It ends with an error and one
line per reason until all hold; a warning of Django's own checks refuses too. It does not read every file of the
archive: `sudo docs/deploy/restore.sh verify-archive` does (step 5), and the restore drill does for the backup.
While a migration is not applied it says so (`readiness.E003`) and leaves the data, the index, the counts and the
refresh for the next run, because their tables may not exist yet. After the line that starts with `Ready:` it
prints one that starts with `Not looked at:` and names the optional steps it does not ask about: `cross_check`,
`import_votes` for the votes of the plenary, `read_discussion` with `import_reports` for the discussion of the
articles, and `read_register` with `match_names` for the person lookup.

| Check | Answer |
|---|---|
| after step 5 | seen (same data on the scratch PostgreSQL, public mode): two errors, `readiness.E008` (no refresh run has completed on this database) and `readiness.E009` (no check-in address), and the notes `I001` (no contact address is sent to the Chamber) and `I002` (the report form is closed) while those two settings are empty |
| after steps 7 and 9 | seen (26 December, with a completed run recorded by hand in the scratch database; 2 seconds): `Ready: public mode is on, the migrations are applied, every stored copy has its file in the archive (the content of the 5 oldest and the 5 newest was compared with its digest; restore.sh verify-archive reads every file), the search index and the paragraph counts are complete, and a refresh run completed in the last days.` |
| with an archive folder that was not copied | seen (an empty folder in its place): `readiness.E005`, `3240 of 3240 stored copies have no file in the archive in …; the first is 9f77…` |
| on a database without any table | seen (an empty SQLite file): `readiness.E003`, `35 migration(s) are not applied: …`, with the command to run, and no other line about the data |

Then time the search, which reads more than any other page. This asks the search page inside the tool container, for two
common words, each twice; the site stays closed:

```
docker compose run --rm import shell -c '
import time; from urllib.parse import urlsplit; from django.conf import settings; from django.test import Client
c = Client(SERVER_NAME=urlsplit(settings.SITE_URL).hostname)
for word in ("wet", "wet", "belasting", "belasting"):
    start = time.time(); answer = c.get("/search/", {"q": word}, secure=True); print(word, answer.status_code, round(time.time() - start, 1), "s")
'
```

| Check | Answer |
|---|---|
| each line: the word, 200, the seconds | expected on an SSD: the second call of a word under 1 s, the first under about 5 s. Seen on 1 January 2027 with the whole of legislature 56 on a PostgreSQL on a slow external hard disk, just started: `wet` 70.7 s and then 4.4 s, `belasting` 20.4 s and then 0.2 s. GitHub's checks run this command and those below in the containers, without data |

If it is slower, do not open the site yet; a slow search holds one of the eight threads that answer readers:

1. **The first call is slow, the second is not**: the database was read from the disk. Run the command again. When only
   the first run after a start is slow, run it as soon as you can after every restart of the server or the database. It helps
   these two words most, and readers may come first: after a restart an open site answers again by itself. When other
   words stay slow, the disk is too slow or the memory too small for the database (1.7 GB): `free -h` shows under `available`
   what is left for it.
2. **The second call is slow too**: give PostgreSQL more memory of its own. It takes 128 MB unless told otherwise; a
   quarter of the server's memory is the usual advice. The `2GB` here is for a server with 8 GB: on another one
   (`free -h`, `total`) write a quarter of its own. Before the site is open:

   ```
   docker compose exec db psql -U parliament -d parliament -c "ALTER SYSTEM SET shared_buffers = '2GB'"
   docker compose restart db && docker compose up -d --wait db
   docker compose exec db psql -U parliament -d parliament -c "SHOW shared_buffers"
   ```

   The setting stays in the database volume. `ALTER SYSTEM RESET shared_buffers` and a restart take it back. If the
   database does not start any more, the value was too large; this takes the line out of its settings file and starts it:

   ```
   docker compose stop db && docker compose run --rm --no-deps --entrypoint sed db -i '/^shared_buffers/d' /var/lib/postgresql/data/postgresql.auto.conf && docker compose up -d --wait db
   ```

   Tried on the
   database above with 512 MB: `wet` 0.6 s on the second call and `belasting` 0.2 s; by then the system also held
   more of the files in memory, so not all of the gain is the setting's.
3. **Still slow**: run `docker compose exec db psql -U parliament -d parliament -c "VACUUM (ANALYZE, PARALLEL 0)"`,
   which renews what PostgreSQL knows about its tables (without `PARALLEL 0` it may ask for more shared memory than a
   container has), and time it again. If that does not help, leave the site closed and look at the server:
   its disk, and what else runs on it.

### 7. The timers: refresh and the daily clean-up

Install the refresh as "Installing the timer" under "Nightly refresh" describes, running it once by hand first, and
copy the daily job the report form promises. That job runs inside the application, so its timer is switched on in
step 10:

```
sudo cp docs/deploy/parliamentgit-purge-reports.service docs/deploy/parliamentgit-purge-reports.timer /etc/systemd/system/
sudo systemctl daemon-reload
```

The run by hand asks the Chamber's site, at most 600 requests at one per five seconds: make it only when the owner
has agreed that the site follows the Chamber every night.

| Check | Answer |
|---|---|
| `systemctl list-timers 'parliamentgit-*'` | expected: one line per timer with its next start (refresh between 02:30 and 03:15, backup about 05:00 after step 8, clean-up 04:15 after step 10) |
| after step 10: `sudo systemctl start parliamentgit-purge-reports.service && systemctl status parliamentgit-purge-reports.service` | expected: `Active: inactive (dead)` with `status=0/SUCCESS` (a one-shot unit that succeeded) |

### 8. Backups

See "Backups and restore" below for what is copied and how it is restored. To set it up:

```
sudo apt install restic
restic version                                                       # 0.17 or later; Debian 13 has 0.18.0
sudo install -D -m 0600 docs/deploy/backup.env.example /etc/parliamentgit/backup.env
sudo sh -c 'umask 077; openssl rand -base64 32 > /etc/parliamentgit/restic-password'
sudoedit /etc/parliamentgit/backup.env                               # the bucket, its keys
sudo mkdir -m 700 /var/lib/parliamentgit-restore                     # where restore.sh may write and delete
sudo sh -c 'set -a && . /etc/parliamentgit/backup.env && restic init'
sudo docs/deploy/backup.sh                                           # the first copy, by hand
sudo docs/deploy/restore.sh drill                                    # prove that it can be read back
sudo cp docs/deploy/parliamentgit-backup.service docs/deploy/parliamentgit-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now parliamentgit-backup.timer
```

**Copy the password in `/etc/parliamentgit/restic-password` to a place outside the server (a password manager)
before the first backup.** The copies are encrypted with it before they leave the server; without it nobody can
read them, and the only other copy of it is on the server the backup is meant to survive.

| Check | Answer |
|---|---|
| `restic init` | seen (with a folder in place of the bucket): `created restic repository <id> at <address>` |
| `backup.sh` | seen: the summary of three copies (`snapshot <id> saved` three times), the list of what is kept, `no errors were found`, then `backup.sh: done. The newest copy of each kind:` and a table with the tags `db`, `archive` and `settings` |
| `restore.sh drill` | seen: `… files in …, each with the SHA-256 digest it is named after`, `… stored copies named by the restored database, each with its file in the restored archive`, the rows per table, then `restore.sh: the drill passed; the scratch database and … are removed.` |

### 9. Being told when something stops

At the check-in monitor create two checks that each expect one signal a day with a few hours of grace. Put the
address of the first in `.env` as `REFRESH_CHECKIN_URL` (see "Check-in monitor") and the address of the second in
`/etc/parliamentgit/backup.env` as `BACKUP_CHECKIN_URL`. The refresh and the backup then report their start, their
success or their failure; a night without a signal raises the alarm at the monitor. The runs made by hand in steps 7
and 8 came before the addresses were set: wait one night, or start both once more (the refresh asks the Chamber's site
again):

```
sudo systemctl start parliamentgit-refresh.service parliamentgit-backup.service
```

| Check | Answer |
|---|---|
| the monitor | expected: both checks green. No monitor has been chosen and no signal has been sent to a real one |

### 10. Opening the site, after the owner's yes

Before asking the owner: step 6 prints `Ready:` and its timing of the search is good, the first backup and the restore
drill of step 8 passed, and both checks at the monitor are green.

**Then the owner says yes, in so many words. Without it, stop here.**

The domain name must already point at the server: the proxy asks Let's Encrypt for a certificate as soon as it
starts, and Let's Encrypt checks the name by calling the server on ports 80 and 443.

```
docker compose run --rm import deploy_check      # once more: it must print the line that starts with "Ready:"
docker compose up -d --wait                      # starts the application and the proxy: the site is public from here
sh docs/deploy/smoke-test.sh https://wetten.example --dossier 56K0714 --legislature 56
sudo systemctl enable --now parliamentgit-purge-reports.timer      # its job runs inside the application, so not earlier
```

To close the site again at any moment: `docker compose stop proxy`. The data stays as it is.

| Check | Answer |
|---|---|
| `docker compose ps` | expected: `db`, `web` and `proxy` with the state `running (healthy)` |
| the smoke test | seen (on the laptop, through the proxy, with the data of the day): one line `ok   <path>` per check, then `All 24 checks passed at …`; with `/about/`, added since, it is 25, and 21 without the two options, which GitHub's checks pass on the production stack. Three more were added for search engines (28 and 24): they fail when the site does not tell them to stay out |
| `sudo ss -tlnp \| grep -E ':(80\|443\|5432\|8000) '` | expected: lines for ports 80 and 443 only. The database and the application are reachable from inside the stack alone |
| `curl -sI http://wetten.example/search/ \| head -n 3` | seen (local ports): `308 Permanent Redirect` with `Location: https://…/search/` |

If the smoke test fails on every line with `no answer`, the certificate is not there yet: `docker compose logs
proxy | tail -n 30` shows why (most often the name does not point at the server yet; the proxy keeps trying by
itself). Seen for an address nothing listens on: every line reads `FAIL <path>  no answer (no connection, a
certificate that is not accepted, or nothing complete within 60 s)` and the last `15 of 15 checks failed`.

Neither the checks of this repository nor the timers watch whether the site answers readers: for that, point an
outside uptime check at `https://wetten.example/healthz` now (it answers `ok`).

Look at a few pages in a browser too, on a telephone as well; `/about/`, and only that page, says that this is a
trial version (`reader/templates/reader/about.html`; take the paragraph out when the trial ends, and then let search
engines in, see below). From here on
`docs/OPERATIONS.md` is the page to keep open.

### Letting search engines in

Until this is done no search engine should list the site: with `SEARCH_ENGINES=0`, the default, every answer carries
`X-Robots-Tag: noindex`. Do not block anything in the proxy or in `robots.txt` for the same purpose: a search engine
never reads that header on a page it may not ask for, and could then list the bare address.

**Who and when: the owner, on the day the trial ends**, together with taking the trial paragraph out of the About page.
Not earlier, and nobody else decides it.

1. In `.env` set `SEARCH_ENGINES=1`, then `docker compose up -d --wait`.
2. `curl -sI https://wetten.example/ | grep -i x-robots-tag` must print nothing, and
   `curl -s https://wetten.example/robots.txt` must name `https://wetten.example/sitemap.xml`. From then on add
   `--listed` to every call of `smoke-test.sh`, or it reports the open site as a fault.

`robots.txt` then names the sitemap and blocks the pages of a single change. Search results, filtered lists, the
report form and the "cite" pages stay out for good. To close it again set the line back to `0`; pages that were listed
disappear as they are visited again, which can take weeks.

### What was run and what was not

Run on the authoring machine on 25 and 26 December 2026 (Windows, no Docker; the numbers are in `README.md`,
"Verified"):

- The two stack files were read by the standalone Compose program (v5.8.1, `config`), with and without the
  required settings. No container was started there. **GitHub's checks do start them**, on every change: they build
  the image, start both stacks without data, run the smoke test against them (the production stack over TLS, with the
  proxy's own certificate), and look at the ports, the proxy's log and an update. They also run step 4 and see that
  only the database runs after it.
- **Not run in a container: step 5 with real data**, the refresh, and the certificate of Let's Encrypt.
- The proxy settings were loaded by Caddy 2.11.9 itself, which served the site over TLS (its own certificate for
  `localhost`, high ports) in front of the application in public mode with the local data. No certificate was
  asked from Let's Encrypt.
- The application in public mode, the readiness check and the smoke test ran on the local SQLite copy and on a
  scratch PostgreSQL 16.2 that holds the same data. The whole test suite ran on both.
- The backup, the retention rule, the restore drill and the two restore steps ran with restic 0.18.0 against a
  repository in a folder, with the scratch PostgreSQL in the place of the database container and small stand-in
  programs in the place of `docker`. **Not run: restic against an S3 bucket, the scripts as root on Linux with a
  real Docker volume, and the systemd units.** The scripts pass shellcheck 0.12 and their tests pass under three
  shells: bash in POSIX mode (Git's `sh`), dash, and for `restore.sh` also bash started under its own name.
- systemd, journald, Docker's journal log driver and the 14-day limit were not run at all: this laptop has none of
  them.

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
is not handled (a declaration to revise the Constitution, a policy note), that is mostly tables without a heading that marks them, that holds only some articles of the bill (one committee's part of a programme law), that is the second or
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
after it), cut by a line that reads as a heading already on the sheet, or whose text would keep a line that reads
like a signature, is stored as "not read" with the reason and with none of its text, and a
document without any amendment heading is stored as a refused sheet. A sheet also gets a note, and counts as read in
part, when lines before its first heading read like an amendment, when it does not start at the number after the
last amendment of the sheet listed before it (as far as that sheet was read; the note follows when that sheet is
read later), or when the first sheet of a dossier does not start at 1. All of it is shown on the dossier's
amendments page with a link to the official PDF. The sponsors of an amendment read by software are its heading and
its signature lines as printed: no name is joined to a listed author or a political group, and to a person only by
`match_names` ("The person lookup" below). One line per sheet
goes to the `bulk` volume (`56K-amendments-*.jsonl`) with the outcome, the amendments read and not read, and each
reason. **The command ends with an error when any request failed, any file could not be read, or anything on a sheet
was not read**, so expect an error from a full run and read the log: on the trial of 20 sheets, 4 of 220 amendments
were not read. The overview of the legislature (`/overview/56/`) and `manage.py coverage 56` then say how many
sheets and amendments were read and how many dossiers have both a comparison and a read amendment. The amendment
lines of the comparison page are computed when the page is asked for; nothing else has to be run.

### Reading the votes of the plenary

```
docker compose run --rm import import_votes 56 --dry-run
docker compose run --rm import import_votes 56
```

Work item 25; optional, and independent of the texts and the amendment sheets (it reads the plenary reports, not
the documents of a dossier; a vote is shown with a dossier only when that dossier's page is stored, so run it
after `import_legislature`). The command asks the Chamber's site for its list of the plenary sittings of the
legislature (one request), then for the integral report of each sitting that is not stored, through the same
fetcher and at the same pace as the other steps: **one request per 5 seconds**. It stores every vote a report
numbers: the counts printed at the vote and with the list of names, the names under each answer, and the question,
agenda heading and result as printed. The readings are made by software and checked by no editor. A vote is tied to
a dossier only by a document number the report prints for it; nothing is taken from a date or a title.

`--dry-run` asks nothing and writes nothing. From the list as last stored it prints how many sittings are listed,
how many are up to date, how many are read from a copy in the archive without a request, how many reports are
asked of the site and how long that takes, and how many votes are stored as not read. On 26 December 2026 the plan
for legislature 56 was: 159 sittings listed, 1 whose report is not available yet, 15 up to date, and "to ask of the
site: 1 list and 143 report(s), about 16 min 46 s at one request per 5 s", so about 17 minutes. Where no list is
stored yet the dry run says so: `import_votes 56 --list-only` stores the list with one request, and a dry run after
it is exact. **The run of the whole legislature has not been made**: 15 reports chosen by hand were read as a trial
(README, "Verified"), on SQLite, and the command has not run in a container or on PostgreSQL.

`--from` and `--to` bound the sitting numbers; `--limit N` asks the site for at most N reports (the list and
reports read from the archive are not counted). `--archive-only` makes no request at all: it reads the reports
whose copy is in the archive from the list as stored, which is the step after an upgrade that changes the reader.
`--refetch` asks again for every report in the range. The command can be stopped and run again: a sitting that is
up to date is skipped, and a report in the archive is not asked for again unless the Chamber's list prints another
state for it (a provisional report that became final). Sittings read for a case file are not touched. The run
stops by itself after five failed requests in a row, or five answers in a row that are not the report asked for
(`--stop-after-failures`, `--stop-after-refused`). When the list cannot be obtained the command stops and asks for
no report; a list stored earlier is used by `--archive-only` only.

What the reader cannot read it does not guess. A vote whose names do not add up to the printed counts, or whose
report has no list of names, is stored as "not read" with the reason and without names. A file that is not the
report of its sitting (a block page, a maintenance notice, a page without the date line of a sitting) is stored as
refused and asked for again by the next run. **The command ends with an error when the list or a report could not
be obtained, and for as long as a refused file or a vote that was not read is stored for the sittings it was
given, whichever run stored it.** Expect that error from every run over sitting 81 of legislature 56: its report
prints two votes with counts and has no annex of names. One line per sitting goes to the `bulk` volume
(`56K-votes-*.jsonl`) with the outcome and each reason.

The votes are then on the Votes page of each dossier whose number a vote prints, on a page per sitting
(`/sittings/56/`), in the coverage figures of `/overview/56/` and `manage.py coverage 56`, in
`/downloads/votes.csv`, the ballots file and the JSON interface. Nothing else has to be run for them. Optional
afterwards, without a request (2 to 3 seconds for the 15 sittings of the trial; about 20 seconds for the 158 sittings of
legislature 56 when every row is computed again, as after a new version of the second reading): `cross_check 56 --check
vote-numbers --check vote-totals`, which counts the votes and the names of each sitting a second way and shows the
result on the sitting pages and on `/checks/56/`. **The nightly refresh does not read votes**: a sitting held after the last run is stored when
`import_votes 56` is run again, which asks for the list and for the new reports only. `deploy_check` does not ask
whether votes were read.

After the upgrade that brings `vote-reader-0.3` (fix item VOT-3: markers and headings in either order, the
electronic-count marker, the section of electronic counts, annulled votes), `migrate` adds the status of a vote and
`import_votes 56 --archive-only` reads every stored report again without asking the site (33 seconds for the 157
reports of legislature 56 on the work copy, 26 December 2026; it ends with its usual error while votes are not read,
18 there); then `match_names 56` (6 seconds) and the vote checks above (16 seconds when every sitting is computed
again). Its summary line adds "annulled as the report states: n" when it stores a vote the report states annulled
("annulled as the report states: 1" on the work copy). Expected on legislature 56: vote-numbers 155 agree, 2
disagree (60, 81), 1 not comparable; vote-totals 91 agree, 1 disagree (60) and 66 not comparable, until the vote
checks read the stored status of an annulled vote (fix item VOT-2).

After the upgrade that brings `vote-reader-0.4` (fix item VOT-4: questions carried over, results printed in words,
votes without quorum, printed conflicts, names not printed), `migrate` adds the conflicts of a vote, the reason its
names are not printed and the part of a question not read (migration 0004), and the same three commands read
everything again without asking the site. The summary line of `import_votes` adds a line "of the votes read: quorum
not reached: n, printed twice differently (both values kept): n, names not printed by the report: n; questions of which
a part is not read: n" (4, 7, 4 and 6 on the work copy, 26 December 2026, with 1,459 votes read, 1 annulled and 0 not
read; the run still ends with its error for the refused file of sitting 78). Expected on legislature 56 until the vote
checks read those fields (fix item VOT-2): vote-numbers 155 agree, 2 disagree (60, 81), 1 not comparable; vote-totals
85 agree, 12 disagree and 61 not comparable.

After the upgrade that brings fix item VOT-5 (a report dated another day than the list is read when its own closing
line prints the listed date), `migrate` adds the date printed at the top of a report beside the date of the sitting
(migration 0005) and marks the sittings refused for a mismatch of dates as read under the earlier rule (their reader
version gets the suffix " (old date rule)"). `import_votes 56 --archive-only` then reads those reports again from the
archive with no request, and leaves every other sitting as it is (1 second on the work copy, 27 December 2026: sitting
78 read with 0 votes, 157 up to date, the run ends without its error); then `match_names 56` and the vote checks above.
Expected on legislature 56: vote-numbers 158 agree; vote-totals 93 agree, 0 disagree, 61 not comparable
(`no-numbered-vote`), 4 the sources differ.

After the upgrade that brings the vote checks `sittings-rules-0.3` with the second reading `vote-count-0.3` (fix item
VOT-2: each vote compared place by place, annulled votes, votes not read, reports without annex, "the sources differ"), only
`cross_check 56 --check vote-numbers --check vote-totals` is run, without a request (158 rows of each computed again,
about 20 seconds); nothing is read again and nothing migrates. Expected on legislature 56 (work copy, 26 December
2026): vote-numbers 157 agree, 0 disagree, 1 not comparable (sitting 78, file refused); vote-totals 93 agree, 0
disagree, 4 "the sources differ" (sittings 102, 135, 146, 159) and 61 not comparable (60 `no-numbered-vote`, 1
`reader-refused`).

### Reading the committee reports

```
docker compose run --rm import read_discussion 56
docker compose run --rm import import_reports 56 --dry-run
docker compose run --rm import import_reports 56
docker compose run --rm import read_discussion 56
```

Work item 28; optional, after the texts and `find_versions`. `read_discussion 56` asks nothing of the site: it reads
the stored main document of every bill and every stored committee report for its printed parts and the passages
under its article headings, and stores, per dossier with a comparison, how many changed paragraphs have a passage
beside them (3 min 27 s for the 1,698 main documents of legislature 56 on a laptop; a second run only counts again).
`import_reports 56` asks the site for the PDF of every document the dossier page lists as a committee report
(VERSLAG, AANVULLEND VERSLAG) of the dossiers that have a comparison, through the same fetcher and at the same pace
as the other steps, **one request per 5 seconds**, one document per transaction, stores its text and reads it; a
report already in the archive is not asked for again, dossiers with a case file are not touched, and `--from`, `--to`,
`--limit`, `--stop-after-failures`, `--stop-after-not-pdf` and `--refetch-unreadable` work as for `import_amendments`.
One line per report goes to the `bulk` volume (`56K-reports-*.jsonl`). **It ends with an error when a request failed,
a file could not be read, or article headings of a report were left unread.** On 26 December
2026, after the 20 reports of the trial, the dry run on a copy of the local database printed: 504 reports listed for
339 dossiers with a comparison, 20 up to date, "to ask of the site: 481 request(s), about 90 min 35 s at one request
per 5 s", 3 listed as larger than 8192 kB. A database that holds none of the trial reports asks for at most 501
(504 less the 3 too large; about 94 minutes by the plan's own 11.3 s per report): the plan counts a report as in the
archive only when the last copy the database holds for its address is a PDF. **That run has not been made anywhere**: 20 reports were read as a
trial (README, "Verified").
`read_discussion` reads a report again, from the stored text and without a request, whenever its reader version changed (`reports-0.7`
and `passages-0.4` since the reading of points, wrapped lists and a second slash in headings; main documents are read
again too; `basis-0.3`, since a commentary on an agreement's articles is listed only, makes every stored reading of both
kinds out of date; main documents are read once more since `sections-0.3` reads a preliminary draft's heading printed in
one block with its title, and since `sections-0.4` opens no draft on those words in lower case without the line that says
it was submitted to the Council of State; `passages-0.5` and `basis-0.4` end an opinion's passages at its sub-headings,
signatures and closing asterisk and say when its article numbers are an agreement's, so every stored reading is read again).
Run `read_discussion 56` again afterwards so that the counts of the overview include the new reports (the pages
themselves read the passages when they are asked for). The nightly refresh does not read reports, and does not read
a main document it stores or stores again for its passages: a text stored again drops its reading, so its passages
are gone from the pages until `read_discussion 56` runs again. **None of it is shown until `DISCUSSION_SHOWN=1` is set
in `.env`** (then restart `web`): the line under a changed paragraph, the Discussion tab and pages, the two CSV files
and the two JSON lists answer "not found" or are left out until then, while both commands read and count as above
(`coverage 56` prints the figures). The plan has about 30 committee reports read by hand first; switching it on is the
owner's choice.

### Rebuilding from the archive only

```
docker compose run --rm import import_texts 56 --archive-only --dry-run
docker compose run --rm import import_texts 56 --archive-only
docker compose run --rm import import_texts 56 --scope main --archive-only
docker compose run --rm import import_reports 56 --archive-only
docker compose run --rm import import_amendments 56 --archive-only
```

After an upgrade that changes the PDF extractor, the amendment reader or the report reader, the stored texts and
readings are made again from the copies in the archive, without asking the site anything. With `--archive-only`
(`import_votes` has the same switch) a document whose last kept answer is a PDF is read from the archive. A document
that would need a request (no PDF kept for its address, not listed over the size limit) is counted as "waiting for a
run that may ask the site", left as it is and not logged; waiting documents are no error. A document with no file, or
listed over the size limit, is printed as such and is not waiting; one whose text is current is up to date (sheets and
reports whose reading is not current are read again from that text). `--archive-only` does not go with
`--refetch-unreadable`. `--dry-run` (new for `import_texts`, both scopes) prints the same plan; its "to be requested
from the site" (`import_texts`) or "to ask of the site" (`import_amendments`, `import_reports`) is the number a run
with the switch leaves waiting. With `--limit`, `import_amendments` and `import_reports` may leave more waiting than
that: the dry run counts an archived copy against the limit before it is read, and the run does not count one it
cannot read, so it goes on further. Since this change the
dry runs of `import_amendments` and `import_reports` count an address whose last kept answer is not a PDF as a
request, as the run treats it, and no longer as read from the archive.

The extractors `pdftext-0.3` (fix item PDF-1: only the letters painted on the page, each once), `pdftext-0.4` (fix
item PDF-2: sideways text read in its own direction), `pdftext-0.5` (fix item PDF-3: columns measured against the
page's own text, tables read row by row within each language), `pdftext-0.6` (fix item PDF-4: lines and paragraphs
from the height of the letters), `pdftext-0.7` (fix item PDF-5: the text a PDF declares for its glyphs is stored;
a declaration that is refused, or a property list that the resources do not hold, is logged once for the file as a
warning of `legislation.pdftext`) and `pdftext-0.8` (fix item PDF-6: a passage in a font that gives no letters is
stored as a block of role "not-text"; it needs migrations `legislation.0011` and `0012`, which change no stored
value: `0012` adds the flag for an area in a page's margin, for which SQLite writes the whole table of text blocks
anew, about a minute and 0.45 GB more on a 1.9 GB database (29 December 2026; not timed on PostgreSQL)) and
`pdftext-0.9` (fix item PDF-8: of a PDF that holds its whole document twice only the first copy is stored; it needs
migration `legislation.0013`, which adds one empty column; the run log of each import step names, for each document so
stored, the page the second copy starts on) and
`pdftext-0.10` (the second PDF series, from fix item PDF-9 on: letters of fonts that declare a false depth, no letter
stored that cannot be known, and none that nobody sees on the page) are such
changes:
every stored text of a dossier read in bulk is then out of date. Its rebuild is the whole sequence above, then
`match_names 56`, `find_versions 56`, `build_change_summary 56`, `read_discussion 56`, `build_search_index --rebuild`
and `cross_check 56`: a text stored again drops the readings made of the old one (the parts of a main document are gone
until `read_discussion` runs). The scheduled refresh also reads again the texts it passes whose version is not
current, so keep it off until the rebuild is planned. The fix plan runs that rebuild once, after the last PDF item.

### The person lookup

```
docker compose run --rm import read_register 56
docker compose run --rm import match_names 56
docker compose run --rm import cross_check 56 --check sheet-signatories
```

Work item 26; optional. `read_register` is the only step that asks the Chamber's data service (`data.dekamer.be`,
on the fetcher's allowlist and paced with the Chamber's site, so **one request per 5 seconds** across both): two
lists and one request per body, 18 requests for legislature 56 on 26 December 2026 (`--max-requests`, default 30,
is checked before the bodies are asked for). It stores every answer as a snapshot and replaces the stored seat and
group lines only when every body was read; the service calls its data test data, and the command prints its notice.
`match_names` makes no request: it makes the roster and joins every printed name of the stored amendments and votes
to a person when exactly one fits, in one transaction, in about 4 seconds for legislature 56; run it again after
`import_amendments`, `import_votes`, a refresh that read new dossier pages, or `read_register`, because a name read
since its last run is shown as printed with no outcome. It ends with an error when an author line prints a member key
with a name that cannot be read or a key was joined differently before; the names are matched all the same. A join
of a member key and a register number that the names printed now no longer make is undone, and the run ends with
that error too, after matching; the next run no longer reports it. The
cross-check after it takes about 8 seconds and makes no request. The nightly refresh runs none of the three, and
`deploy_check` does not ask whether they ran (it names them in its line `Not looked at:`). Nothing about a person but names, keys and the register's labels and
dates is read into the tables; the register's answers are stored whole and also carry a language code and other
fields per line that nothing reads (`LICENSE-DATA.md`). A backup of the archive holds them too.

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
December 2026, while other work ran on the laptop; not the production machine). With the whole legislature (1 January
2027, 1,582,846 paragraphs) it mostly took 0.2 to 0.9 s from memory and up to 71 s from a slow external hard disk; see
"Bringing the data over".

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
heading is not recognised and is counted as text. Since `stagefinder-0.3` a block that holds only "TABELLEN" or
"TABLEAUX" also starts an annex (the tables of a general accounts bill); after that upgrade run `find_versions 56`,
`build_change_summary 56`, `read_discussion 56` and `cross_check 56`.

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

The form promises periods that a daily job must carry out. `docs/deploy/parliamentgit-purge-reports.service` and
its timer run it every day at 04:15 ("First deployment on a server", step 7; never installed or run):

```
docker compose exec -T web python manage.py purge_reports
```

It erases reply addresses older than `REPORT_CONTACT_DAYS` (90) and deletes reports older than `REPORT_KEEP_DAYS`
(730); `--dry-run` only counts. It warns when reports have waited unread for longer than the first period.

The form tells readers that no network address is stored. The application's access log therefore records time,
request and status only. The proxy of the production stack writes no access log and removes the reader's address
and headers from its error lines (`docs/deploy/caddy/Caddyfile`). Anything else placed in front of the site (a load
balancer, the host's own proxy) must not keep client addresses either, or the notice on the form must be changed to
say how long they are kept.

## Backups and restore

What has to survive the loss of the server:

| What | Where it lives | Why | In the nightly backup |
|---|---|---|---|
| Database | volume `parliamentgit_pgdata` | everything that was read and decided: dossiers, texts, versions, changes, releases, reports; releases cannot be rebuilt bit for bit | yes, as a dump (tag `db`) |
| Evidence archive | volume `parliamentgit_archive` | the saved official pages and PDFs, one file per digest; which address each file came from is recorded in the database only | yes (tag `archive`) |
| Settings | `.env` | the site's secret and the database password | yes (tag `settings`) |
| Manifests | `manifests/` in the repository | the editor's links, text versions and expectations | no: they are in git |
| Certificates | volume `parliamentgit_caddy_data` | the proxy obtains new ones by itself | no |
| Logs of the bulk runs | volume `parliamentgit_bulk` | one file per run, for reading a failure | no |
| The password of the backups | `/etc/parliamentgit/restic-password` | without it no copy can be read | **no: keep it outside the server yourself** |

The database and the archive belong together: the archive alone is a heap of files without names, the database
alone has lost its evidence. `docs/deploy/backup.sh` therefore dumps the database first and copies the archive
after it. The archive only ever gains files, so the copy made second holds every file the dump names.

### What one night does

`parliamentgit-backup.timer` starts `docs/deploy/backup.sh` at 05:00 (plus up to 15 minutes), after the refresh.
The script uses [restic](https://restic.net/): everything is encrypted on the server with the password before it
is sent, a file that did not change is not sent again, and each night is a complete copy that can be restored by
itself. In this order:

1. A dump of the database (`pg_dump`, custom format, not compressed so that restic can recognise the parts that
   did not change) goes from the database container straight into the repository. No file is written on the
   server. If the dump fails half-way, restic stores nothing and the script ends with an error (seen).
2. The files of the archive. A file that is still being written (its name starts with `tmp`) is left out.
3. `.env`.
4. Copies that are neither the newest of one of the last 30 days nor the newest of one of the last 12 months are
   removed (`restic forget --keep-daily 30 --keep-monthly 12 --prune`, for each of the three kinds separately).
5. The repository is checked (`restic check`: its structure, not every stored byte; the drill below reads the
   bytes).

The script deletes nothing on the server. It needs root, because the archive volume lies under Docker's own
folder. When a step fails it says which, exits with an error (the unit then shows as failed) and, when
`BACKUP_CHECKIN_URL` is set, reports the failure to the monitor.

Measured on the authoring machine on 25 and 26 December 2026 (restic 0.18.0, a repository in a folder on the same
disk, the day's data: a database of 841 MB with the search index and an archive that was still growing, 5,434
files at the first backup and 5,582 at the second):

| | |
|---|---|
| First backup (25 December) | 86 seconds. The dump is 980 MiB and takes 175 MiB in the repository; the archive is 1.19 GiB and takes 0.93 GiB (PDFs hardly compress). The repository: 1,130 MB |
| A second backup into the same repository (26 December: 148 new archive files; the database had been replaced by its restored copy in between) | 20 seconds. The repository grew to 1,205 MB: 62 MiB for the dump, 13 MiB for the new files |
| A second night in an earlier trial (130 new archive files, one changed row, the smaller database of route B) | 19 seconds; 14 MiB added |
| 420 nights in a row (small stand-in data) | 1,260 copies made, 120 kept: for each kind the last 30 nights and the last night of each of the 10 months before them |
| A dump that fails half-way | the script ends with `FAILED while dumping the database into the repository`; the number of stored copies is unchanged |

Uploading to a bucket was not measured: the first night sends about 1.1 GB.

### The restore drill

A backup that was never restored is a hope. The plan's decision (section 7.3) is one drill before the site is
announced and then two a year at least; once a month is better and costs a few minutes (134 to 228 seconds in the four runs below). Also after every
change to the backup:

```
sudo docs/deploy/restore.sh drill
```

It fetches the newest dump and the newest archive into a new folder below `/var/lib/parliamentgit-restore`, loads
the dump into a scratch database (`parliament_restore_drill`, beside the live one in the same database server),
computes the digest of every restored archive file and compares it with the file's name, checks that every stored
copy the restored database names is among those files, prints the number of rows per table and the time of the
newest stored copy, and removes the scratch database and the folder. It does not touch the live database's tables
or the live archive, and the site stays up. It needs free disk space for one copy of the archive, one dump and
one more database: about 3.2 GB on the data of 26 December 2026 (an archive of 1.21 GiB, a dump of 980 MiB and
a database of about 820 MB; the free space of the disk, read every five seconds, was 3.2 GB lower at its lowest
and came back when the drill ended).

Read three things in its output:

1. `… files in …, each with the SHA-256 digest it is named after`: the files are intact.
2. `… stored copies named by the restored database, each with its file in the restored archive`: the two halves
   belong together.
3. `newest stored copy (UTC)`: the date must be last night's. An old date means the backup is not the newest data.

Seen on the authoring machine with the day's data, twice. On 25 December, after the first backup, in 228 seconds:
`5434 files in …, each with the SHA-256 digest it is named after`, `3240 stored copies named by the restored
database, each with its file in the restored archive`, then `dossiers 1963`, `documents 5304`, `stored copies
3240`, `document texts 1270`, `paragraphs 1170291`, `releases 2`, `newest stored copy (UTC) 2026-12-25 14:17` and
`restore.sh: the drill passed`; nothing was left below the restore root. On 26 December, after the second backup,
in 175 seconds: `5582 files in …`, the same rows, passed, nothing left. A third time that day, after the script
was changed in review and with the restore root named in the settings file only: 143 seconds, the same lines,
nothing left; and a fourth time with the script as it is committed: 134 seconds, the same lines, nothing left.
(The archive holds more files than this database names: the folder is shared with other copies of
the database on the same laptop, which were being filled at the time.)
Seen when a stored copy was missing from the archive (a row added by hand for the trial): `1 of 3241 stored copies
of the restored database have no file in the restored archive`, an error, and the scratch folder kept for
inspection (`restore.sh clean <folder>` removes it). Seen when a file of the repository itself was damaged on
purpose (the small stand-in repository): restic stopped at the first step with `Fatal: cannot dump file: …
ciphertext verification failed` and the script went no further.

### Restoring for real

The server is lost, or the data on it is wrong. On a new server do steps 1 to 3 of "First deployment" (the `.env`
comes out of the backup: see below), install restic, put back `/etc/parliamentgit/backup.env` and the password
file from your own copy, then:

```
sudo mkdir -m 700 /var/lib/parliamentgit-restore
sudo docs/deploy/restore.sh fetch /var/lib/parliamentgit-restore/now         # dump, archive and .env of the newest backup
sudo cat /var/lib/parliamentgit-restore/now/settings/.env                    # the old settings, to copy into .env
docker compose build && docker compose up -d --wait db                       # the database only: nothing is public yet
docker compose run --rm import migrate                                       # the tables, and the volume of the archive
sudo docs/deploy/restore.sh archive /var/lib/parliamentgit-restore/now       # adds the files; never overwrites
sudo docs/deploy/restore.sh database /var/lib/parliamentgit-restore/now --replace-live-database
docker compose run --rm import deploy_check                                  # read it before the next line
docker compose up -d --wait                                                  # opens the site
sh docs/deploy/smoke-test.sh https://wetten.example --legislature 56
sudo docs/deploy/restore.sh clean /var/lib/parliamentgit-restore/now
```

The backup holds the data, not the memory setting of the database (`shared_buffers`, step 6). If the old server had one,
set it again on a new server and time the search as in step 6, before the line that opens the site.

A new server has no timers yet: then install and switch on the three of them (refresh, clean-up, backup) with the `cp`,
`daemon-reload` and `enable` lines of steps 7, 8 and 10. Do not run `restic init` and make no new password: the
repository of the backups exists.

On a server that is still running, stop the refresh first (`docs/OPERATIONS.md`, "Stopping the refresh"): the
`database` step ends every connection to the live database, and a refresh that runs at that moment fails.

- `fetch` takes the newest copies. For the database of an earlier night, list them (`sudo sh -c 'set -a &&
  . /etc/parliamentgit/backup.env && restic snapshots --tag db'`) and name one: `sudo DB_SNAPSHOT=<id>
  docs/deploy/restore.sh fetch <folder>`. The archive is always taken from the newest copy: it only gains files.
- `database` loads the dump into a new database beside the live one (`parliament_incoming_<time>`) while the site
  stays up. Only when that is complete does it stop the web service and exchange the names in one transaction: the
  live database becomes `parliament_before_restore_<time>` and the loaded one `parliament`. Nothing is dropped:
  the command prints the line that removes the old database once the site has been checked. It refuses without
  the words `--replace-live-database`, and it reads the dump through once before it makes anything. The disk must
  hold the old database and the new one side by side.
- **When the `database` step fails, the live database is as it was.** A load that fails (a full disk, a damaged
  dump) happens before anything live is touched: the site kept running, the half-loaded copy is removed, and the
  command says so and ends with an error. When the exchange of the names fails, neither name has changed (they
  change together or not at all) and the command starts the web service again; if it cannot, its last lines say
  that the web service is stopped and give the command that starts the site, `docker compose up -d --wait`.
- To go back after a restore that turned out to be the wrong one, the database as it was is still there until you
  remove it: `docker compose stop web`, then `docker compose exec -T db psql --username parliament --dbname
  postgres --command 'ALTER DATABASE parliament RENAME TO parliament_restored' --command 'ALTER DATABASE
  parliament_before_restore_<time> RENAME TO parliament'`, then `docker compose up -d --wait` (the stop and the two renames were
  run as written on 26 December, through the stand-in for `docker` on the scratch PostgreSQL, after the trial in
  the table below: both answered `ALTER DATABASE` and the earlier database was `parliament` again; the last
  command was not run).
- `archive` first verifies the fetched files, then copies those the live archive lacks, then verifies the live
  archive.
- The search index and the counts are in the dump: nothing has to be built again. A refresh that ran after the
  backup is simply repeated by the next refresh.
- Releases published after the backup are lost with the server. Nothing else is: every other record can be read
  again from the Chamber.

Every folder `restore.sh` writes into or deletes is resolved first (links and `..` included) and accepted only
when it lies strictly below `RESTORE_ROOT` (default `/var/lib/parliamentgit-restore`, which must exist): the root
itself, a path that leaves it, a relative path and an empty value are refused, and so is an empty, relative or
missing `RESTORE_ROOT`. The root can be named in `/etc/parliamentgit/backup.env`: every step reads it there, and a
line there wins over a variable in the environment (which `sudo` does not pass on in any case). The default is not
below `/var/tmp`, because a new Debian 13 removes what has lain there for 30 days, and that would include the empty
root between two drills (Debian's release notes for version 13, section 5.2.1; not observed on a server).

The tests in `tests/test_deploy_kit.py` try each refusal with `sh` and with bash started under its own name. That
second run is there because of a fault found in review on 26 December 2026: under `sh` the guard held, but
started as `bash docs/deploy/restore.sh clean <folder>` with a root that did not exist, the script printed the
refusal and then deleted the folder, because bash does not end a script for a failure inside `$( … )` and the
guard went on with an empty root. Reproduced in a scratch folder; the refusals no longer pass through `$( … )`,
and with any unusable root `clean`, `fetch`, `archive`, `database` and `drill` now stop before they do anything,
in both shells.

Seen on the authoring machine on 25 and 26 December 2026, with the scratch PostgreSQL in the place of the database
container, a stand-in for `docker` and a folder in the place of the archive volume:

| Step | What happened |
|---|---|
| `fetch` | 26 seconds on 25 December: a dump of 1,027,273,055 bytes, the archive (5,434 files) and `settings/.env`. Again on 26 December, twice, with the root named in the settings file only: 20 seconds each time, 5,582 files and a dump of 1,027,274,403 bytes |
| `database` without the flag | refused with the line that names `--replace-live-database`; nothing was called (a test) |
| `database … --replace-live-database` | 26 December, 50 seconds, and 44 seconds with the script as it is committed: the dump loaded into `parliament_incoming_20261226075629` beside the live database, the web service "stopped" (the stand-in said so), both names exchanged in one call; the database as it was kept as `parliament_before_restore_20261226075629` (818 MB), the new one 820 MB with 1,170,291 paragraphs, 1,086,117 rows of the search index, 3,240 stored copies and 1,963 dossiers, as before. (On 25 December the step still moved the live database aside first and loaded afterwards; that took 61 seconds) |
| the same with a dump cut off after 300 MB, started with bash | 13 seconds, and 11 with the script as it is committed: `pg_restore: error: could not read from input file: end of file`, then `FAILED (exit status 1). The live database parliament was not changed`, the half-loaded copy removed, `the web service was not stopped`; the databases and their sizes were as before |
| the exchange of names, when the second cannot be made | with two empty databases on the scratch PostgreSQL: the command failed and the first name was unchanged too |
| a load, an exchange and a stop that fail | tests with a stand-in that fails at that call: what was called and what was not, with `sh` and with bash |
| `archive` | 25 December, 136 seconds, into a folder that held the 41 files of two of the 256 subfolders: the fetched files verified, `the live archive had 41 files and has 5434`, then all 5,434 verified. Again on 26 December on a copy of two subfolders, with `sh` and with bash: `the live archive had 17 files and has 42`, all verified |
| `clean` | 2 seconds; nothing left below the restore root |

Not seen: any of this as root on Linux, with a real Docker volume, a real `docker compose stop` or `start`, or a
bucket. A full disk was not produced: the failing load was a dump that ends early.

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
sudoedit /etc/systemd/system/parliamentgit-refresh.service   # set WorkingDirectory to the folder of the deployment (the one with .env)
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
backups (see "Backups and restore"). The feeds (see "Feeds" under "Data for reuse") read what the refresh records and
need no step of their own. The refresh does not send conditional requests: every
comparison downloads the page.

## Front-end file

`reader/static/reader/island/compare-island.js` is built from `frontend/` and committed, so the image needs no
Node. To change it: `cd frontend && npm ci && npm run build && npm test`, then commit the built file.

## Known gaps

- **The site has never been deployed.** No server, domain name, backup storage, check-in monitor or contact address
  for the Chamber has been chosen. The production stack runs in the automatic checks on GitHub only, for a few
  minutes and without data. Importing, checking and publishing inside the containers have not been executed.
- The backup and restore scripts ran on the authoring machine against a repository in a folder with stand-ins for
  `docker`, never as root on Linux, never against an S3 bucket. The systemd units, the journal's 14-day limit and
  Docker's journal log driver were not run at all.
- Nothing in the repository watches from outside whether the site answers; the check-in monitor only hears from
  the refresh and the backup.
- The memory the stack needs was not measured, nor the search on an SSD with the whole legislature, and neither was the time of the first image build.
- The reader test planned with this item (one journalist and one researcher using the site) was skipped by the
  owner's decision.
- No rate limiting or caching layer in front of the JSON interface and the CSV downloads; a slow or repeated
  download holds one of the eight threads of the web service for as long as it lasts (see "Data for reuse").
- The threaded web workers and a download slower than 30 seconds have not been tried against a running container
  (see "Data for reuse" for the command to try).
- The page that restores a comparison with a selected change takes 2.8 to 3.5 seconds for the dossier with the most
  versions (56K909, 7 versions; local database, 2026-12-25) and under 0.2 seconds for the two cases. Of 632 such
  pages tried, five took over 2 seconds. The time goes into following the paragraph through every version, which
  the change detail has done since work item 11.
- The code is under the MIT licence (`LICENSE`); the licence of the data (CC BY 4.0, `LICENSE-DATA.md`) does not cover it.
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
- Logs stay on the server (the journal, 14 days); nothing ships them elsewhere.
