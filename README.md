# Belgian Law Diff

Called Parliament Git until 1 January 2027. Identifiers that software or a server depends on keep the old name: the Python
and frontend packages, the services, Docker image, volumes and folders of the deployment, the XML namespace
`urn:parliamentgit:document:1` and the release format `parliamentgit-dossier-1`.

Reconstructs how a bill changes through a parliament, with every statement tied to a source you can open.
First jurisdiction: the Belgian federal Chamber. Original product design: `Who-Wrote-the-Law.md`. Current plan, the
Scope (Belgian federal parliament only) and the work-item table: `docs/DEVELOPMENT-PLAN.md`. Specifications: `openspec/specs/`.

## Status

Built so far (see the table in the plan): the evidence foundation, its hardening, document text,
amendments with an editor's review desk, plenary votes, an XML form of each document rendered by XSLT, a comparison of text versions, numbered releases with a read-only JSON interface, a timeline, a second case, the dossier pages of the whole current legislature (`manage.py import_legislature 56`), the text of the bill and of each adopted text for the dossiers of that legislature that have one (`manage.py import_texts 56`), and for those dossiers a comparison of versions that software locates in the texts and marks as not checked by an editor (`manage.py find_versions 56`). For every dossier with two or more versions the paragraphs unchanged, reworded, removed and added between the earliest and the latest version are counted and stored (`manage.py build_change_summary 56`; a dossier in which a version is found to run on into an annex is not counted and is named with that reason), shown on the dossier and on its comparison page as "text changed in the Chamber", and listed for the whole legislature at `/overview/56/`, which opens with what is covered, says that no editor has checked the comparisons found by software, and counts the dossiers by the status the Chamber prints ("where bills stop"); `manage.py coverage 56` prints the same coverage figures. Since work item 19b the comparison (`diff-0.3`) reads two things from the printed line ends of the stored text, for comparing only: a word broken at the end of a line is compared as the other version prints it, and a line that holds only the number of an article, chapter, title, section or book inside a stored block is taken as a heading of its own. Both versions are still shown as printed, and how often either was done is stated on the comparison, beside the counts and in the coverage. After a change to the dossier-page parser, `manage.py reparse_pages 56` reads the stored pages again without asking the site and corrects the dossiers whose records differ. To follow the legislature while it runs, `manage.py refresh 56` (work item 22; `docs/DEPLOYMENT.md`, "Nightly refresh") asks the site for new dossier numbers and for the dossiers that are not final, within a fixed number of requests a night, writes what changed and records each change with the value before and after; `/changes/` and `/changes/latest/` show them. A bill that lists no adopted text has its main document read by the same run when it holds no text (work item 19b), so a new bill gets its text without the bulk text step. It has run once, by hand, for 20 requests; the timer that would start it every night is written and not installed, because there is no server yet. Amendment sheets of the dossiers read in bulk are read by `manage.py import_amendments 56` (work item 24): each amendment as printed, marked as read by software and not checked by an editor, and what the reader cannot place is stored as not read with its reason and is never shown as read. Its sponsors are the heading and the signature lines as the sheet prints them, joined to no political group; since work item 26 a printed name is joined to a person only by the person lookup below. The comparison then shows, under a changed paragraph, which read amendment proposed matching wording, as a match made by software on wording and never as the cause of the change. It was run in full for legislature 56 on 25 December 2026 (see "Verified"): 804 of the 807 listed sheets were asked for, 5,397 amendments were read and 566 found on the sheets were not read (9.5% of 5,963; the 20 sheets of the trial had given 1.8%). Each step of that reading is answered again by one to three other program methods written apart from the first (`manage.py cross_check 56`, work item 29): where a version of the text starts and ends, the text read from the PDF, the number and date of a document, the counts of changed paragraphs and the amendments on a sheet; the answers are stored side by side, the disagreements are listed first at `/checks/56/`, and the dossier and comparison pages say per version whether the program methods agree. The dossier page is also tested against five rules it must satisfy on its own; that is one source and no second method, and is counted apart as "no rule is broken" or "a rule is broken". Agreement of methods is evidence, not proof: nothing is "verified" by it, and methods that share an input share its errors (the page says what each shares). Where the Chamber's own documents print two different values and the methods read each alike, a row may have the verdict "the sources differ", with both printed values shown and nothing corrected; a row that is not comparable names its reason with a fixed key (its reason class), and `cross_check` prints the rows of each class (fix item PREP-1). Since fix item FCT-1 the date on a document's cover is
compared with the dossier page as a fact of its own (taken, by the owner's definition, as the document's own date beside the filing and
distribution dates; no published rule of the Chamber saying what the cover date is was found): it agrees from 21
days before filing up to the later of the two page dates, but at most 90 days after filing unless the cover says it replaces the document
distributed before, and outside that window the row is "the sources differ" once the Dutch and French
covers agree and a plain text search of the stored dossier page confirms the page's dates (16 rows of legislature 56). Since fix item VOT-1 the second reading of the votes knows a marker or a heading by its words, compared without spaces, accents or capitals, and shares no pattern with the vote reader; it compares each vote's markers, its line in the annex and its form, and the numbers 1 to n, so the sittings whose vote numbers disagree rose from 7 to 12 for legislature 56, as the fix plan expects before the reader itself is fixed. Since fix item VOT-3 the vote reader (`vote-reader-0.3`) has a grammar of its own for the same markers and headings (either word order, spaces or none, the marker of an electronic count, headings of the annex in either language order with any dash, the section of electronic counts as an annex), stores a vote the report states annulled with that status and no count or ballot, and marks a question carried over only where the report asks whether an earlier result holds; the sittings whose vote numbers disagree fell back to 2 (60 and 81), each for a reason left to the next fix items. Sitting 60 also disagrees in the vote totals, a disagreement new with this item: the check still compares the annulled vote 43 as a vote read, until the vote checks read the stored status (VOT-2). Since fix item VOT-4 (`vote-reader-0.4`) every vote found in legislature 56 is read but the annulled one: a question carried over is checked against the vote it names ("de vorige", "een vorige", a number) and only that question is marked when it fails; the result of an electronic count printed as green lights, or printed only in the annex, is read; a vote after which the report states that the quorum was not reached is stored as "quorum not reached, n took part", never as rejected (an electronic count after "Het quorum is niet bereikt." alone, sitting 49, as "quorum not reached" with no number); a vote whose report prints a count or a total twice, differently, is kept with both printed values and the words of the difference, and nothing is corrected; and where the report prints counts without names (no annex, technical reasons, the end of the file) the counts are read and no ballot is stored. Votes not read fell from 18 to 0 and notes of the reader from 7 to 1. The vote checks do not read these states yet (VOT-2), so vote-totals shows 12 disagreements, each named under "Verified". Since fix item VOT-5 a report dated another day than the Chamber's list gives is read when its own closing line prints the listed date (sitting 78 of legislature 56: the sitting of 27 November, closed on 28 November, the day the Chamber lists it under); both dates are stored and shown on the page of the sitting, and every other mismatch of dates is still refused. Where the Chamber's page prints the submission date without its label (208 dossiers of legislature 56), the overview, the timeline and the JSON say so. The editor's review desk is at `/review/` (create a login with `manage.py createsuperuser`). The
application imports a Chamber dossier page and the PDFs of its documents into immutable snapshots and records (for a dossier read in bulk, only the PDFs of the main document, the adopted texts and, with `import_amendments`, the amendment sheets),
reads the PDF text into language columns with citable anchors (since fix item PDF-1, `pdftext-0.3`, only the letters
painted on the page and each of them once: not text outside the page, clipped away, invisible or white on white, nor
a letter drawn twice for a bold effect; since fix item PDF-2, `pdftext-0.4`, text printed sideways, such as a
landscape table on a portrait page, is read in its own direction and not backwards; since fix item PDF-3, `pdftext-0.5`,
the gutters between columns are measured against the page's own text, in em and word spaces, from the aligned edges
of its columns or a drawn rule, so two columns 6 pt apart are no longer read as one line and the stretched spaces of
justified prose are no gutter, a band takes a gutter of the page only where its own lines show it, and a band with a
column of figures is a table, read row by row with a tab between its cells, within each language; since fix item
PDF-4, `pdftext-0.6`, a word joins the line whose letters it overlaps, so subscripts and footnote calls stay in their
line, and a paragraph ends at a blank line measured for its type size; since fix item PDF-5, `pdftext-0.7`, the text
a PDF declares for its glyphs, such as the trema a font gives no character for or the capitals of small capitals, is
what is stored; since fix item PDF-6, `pdftext-0.8`, a passage in a font that gives no letters is stored as "not
read", with its area and the font's name, and never as the font's codes; since fix item PDF-7 the check of that
text reads the file a second time with PDFium by the same principle and its own means, `pdfium-text-0.2`: only the
letters PDFium shows to be painted, each once, glyphs without a letter left out, and no share of letters or lines
tolerated; since fix item PDF-8, `pdftext-0.9`, of a PDF that holds its whole document twice only the first copy is
stored, the pages and the data say from which page the second starts, and the check confirms it with PDFium's own
text, `text-rules-0.3`; on branch `pdf-series-2`, since fix item PDF-14, `text-rules-0.4`, the check also counts stored lines
that are cut where the page shows one line, words parted or joined otherwise than on the page, and a column stored under
the other language; there, since fix item PDF-15, `pdftext-0.10`, columns and cells that were joined into one line are
read apart, and since PDF-16 the two languages of an amendment sheet, since PDF-17 rows and words are told by their own type,
since PDF-18 a column whose text does not tell its language takes that of the pages beside it, and since PDF-19 a note at the
foot of a column is stored as a footnote),
checks a case
against expectations declared by an editor, reads each amendment on an amendment sheet into its own record (since fix
item AMD-1, `amendments-0.4`, all the names printed under an amendment sign it, however many, also where a bracket is
misprinted, and an amendment whose text would keep a line that reads like a signature is not read; since fix item AMD-2,
`amendments-0.5`, a heading may lack its "van" or "de" or stand in the other language, and the language of a column is
told by its running text; since fix item AMD-3, `amendments-0.6`, more forms of the line that names the article are
read, and where the sheet misprints a quotation mark the proposed wording is told from the instruction by both columns
together, with a note on the amendment, or the amendment is not read; since fix item AMD-4, `amendments-0.7`, a proposal
annexed to an amendment has its own part, and a table in the justification or a letter behind the names is left out
with a note; since fix item AMD-6, `amendments-0.8`, a paragraph has the same role in both languages, and `incomplete`
says for each amendment whether something printed with it was not read; since fix item AMD-7, `amendments-0.9`, an
amendment whose wording is not read keeps the names that sign it when the reason leaves no doubt about them; since fix item AMD-8, `amendments-0.10`, the number of a note that stands apart is put
before the line it is level with), and
serves an overview page per dossier, a text page per document, an amendments page and a votes page. From the plenary report it stores each
roll call with every member's ballot, and each decision with the report's own sentences; an editor links
decisions to amendments in the manifest.

Votes of a whole legislature (work item 25): `manage.py import_votes 56` reads the Chamber's list of plenary sittings
and, for each sitting, the integral report, and stores every vote the report numbers: the counts printed at the vote
and with the list of names, the names under each answer as printed, and the question, agenda heading and result as
printed in both languages. These votes are **read by software and checked by no editor**. A vote is stored as read
only when the names add up to the printed counts; otherwise it is stored as not read, with the reason and without
names. A vote is tied to a dossier only by a document number the report prints for it, such as "(1550/8)"; nothing is
inferred from a date or a title, and what was voted on (amendment, article, whole text, motion) is stated only when
the printed line says so. What stands near a vote and is not printed for it is given to no vote and listed on the page
of the sitting: a question that no numbered vote follows directly, a note in brackets that does not stand right after
a vote, a bracket such as "(2024/2025)" that is no document of a dossier. A file that is not the report of its sitting
(another date that its own closing line does not explain, no date line, another sitting, a block page) is refused whole and asked for again by the next run, and
the command ends with an error for as long as a refused file or a vote that was not read is stored for the sittings it
was given, also when an earlier run stored it. Shown on the Votes page of a dossier, on a page per sitting
(`/sittings/56/`) and in the
coverage figures; offered as `/downloads/votes.csv`, in the ballots file and as three JSON lists. **So far only a
trial of 15 of the 159 listed sittings has been read; the full fetch has not been run** (see "Verified").

What the documents print under an article number (work item 28, "why it changed"): `manage.py read_discussion 56`
reads the stored main document of every bill for its printed parts (memorandum, commentary on the articles,
preliminary draft, opinion of the Council of State, the bill, annexes), from the headings the Chamber prints in both
languages (a heading is a block of its own, except that the draft's is also read when the line saying it was submitted to
the Council of State and the draft's title stand in the same block; the draft's words not printed in capitals are its
heading only with that line, since `sections-0.4`), and cuts the commentary and the opinion into passages at their article headings ("Art. 5", "Artikelen 5
tot 9", "Art. 5 à 9"), a passage ending also at a line that prints only "Opschrift" or "Intitulé", which heads what is
said of the title of the text, and in an opinion also at the Council's own sub-headings, the signatures and a closing
asterisk (`passages-0.5`); `manage.py import_reports 56` fetches the committee reports of the dossiers that have a
comparison and reads their article-by-article discussion and the sentences that print a vote of the committee, as
printed. A passage is tied to an article **only by the heading it stands under**, never by its wording, and is shown
beside a changed paragraph only when its numbers are those of the earlier version compared: the commentary those of
its own bill, unless it is about the articles of an agreement the bill approves (its heading names the agreement, or it
prints an article number beyond the bill's own articles), in which case it is listed only; a report those of the main document, or of the articles adopted at first reading for a report of the
second reading. The opinion of the Council of State speaks in the numbers of the preliminary draft, which are never
set beside the bill's: it is listed only, with a note saying whether the draft and the bill print the same number of
articles divided alike; where article headings of an opinion stand under its examination of an agreement, their
numbers are the agreement's and the opinion's numbering is stored as not established (`basis-0.4`). Every other passage is listed on the dossier's Discussion page (`/d/<code>/discussion/`) and
shown beside no change, and is counted. The article a changed paragraph stands under is one of the version's own: a
heading quoted from another act ("Art. 14/3" inserted by article 6) opens none, and where a heading was not read the
paragraphs in between stand under no article. Under a changed
paragraph the comparison shows a collapsed line "Printed under this article number: the commentary (document 001,
p. 4) · …", each passage with its page of the official PDF; nothing on the site says that a passage is the reason for
a change. All of it is **found by software and checked by no editor**; the parts are cross-checked against the
bookmarks of the PDF (`cross_check 56 --check document-parts`). Offered as `/downloads/passages.csv`,
`/downloads/committee_votes.csv` and two JSON lists. **None of it is shown unless the deployment sets
`DISCUSSION_SHOWN=1`** (off by default): the plan has about 30 committee reports read by hand before anything is
shown, and that reading has not been made. **Only 20 of the 504 committee reports listed for compared dossiers have
been fetched; the full fetch has not been run** (see "Verified").

Person lookup (work item 26): one person behind each printed name, only where the evidence allows it.
`manage.py read_register 56` asks the Chamber's data service (`data.dekamer.be`; 18 requests for legislature 56)
for the persons it lists in the plenary assembly and in each political group, with the dates it prints, and stores
every answer as a snapshot. The service says of its own data that they are test data, not necessarily complete or up
to date: it is used only to say who sat in the legislature, how the register prints each name, and which seat and
group lines it prints with which dates, each shown as printed with the day it was read and never as a person's group
today. `manage.py match_names 56` makes the roster of the legislature from those lines and from the member keys of
the stored author lines (a key and a register number are one person only when exactly one person on each side has
the same full name; a number never joins anything), then joins every name the stored amendments and votes print
(signature lines, names in headings, names under votes) to a person of the roster **only when exactly one person
fits**, setting aside case, accents, spacing, the order of the names and printed initials and never correcting a
spelling. A name several persons fit, a name printed with a title of the government (a minister is never joined to a
member of the same name), text that is not a name and a name nobody has are joined to nobody and stored with the
reason; every join is stored as matched by software, not checked by an editor. `cross_check 56` compares, per
amendment sheet, the persons its signature lines were joined to with the authors the dossier page lists for it
("program methods agree", never "verified"). The amendments page links a matched name to the person's page and
gives the reason for every other; a member page lists the documents listed with the person as author, the amendments
signed and the ballots as read by software, with how complete that reading is; the members page publishes the rates;
the amendments and ballots files and JSON lists give the key and the outcome of each printed name, and
`/downloads/roster.csv` and `/downloads/register_lines.csv` the roster and the register's lines. There are no scores,
rankings, attendance or loyalty figures, comparisons, charts or party totals. **Privacy:** about a person the site's
tables keep only the names as printed, the Chamber's two keys and the seats and groups the register prints, with
their dates; no date of birth, address, telephone, e-mail, photograph or language group is read into them or shown.
The register's answers are kept whole as stored copies, which do carry a language code and other fields per seat or
group line that the site never reads; they hold no date of birth, address, e-mail or photograph (`LICENSE-DATA.md`). Run on the local database copy only, with the ballots of the 15 trial sittings measured apart
(see "Verified").

For reuse (work item 20, described in `docs/API.md`): every paragraph of a document text, every change in a
comparison and every roll-call vote has a "cite" control that gives a reference in English, Dutch and French, as
BibTeX and as CSL-JSON, built by the server from stored facts only, and usable without JavaScript. A reference
names a release only for what that release froze, read from the same stored copy; otherwise it says "working copy". A comparison's
address restores the two versions, the language and the selected change; a dossier with a release also has that
comparison under the release (`/r/<number>/d/<code>/compare/`), computed from the frozen texts. A mistyped
parameter is refused instead of silently showing another view. The JSON interface has nine paged lists (dossiers,
members and votes of a legislature; documents, text versions, amendments, roll calls with ballots and votes of a dossier; the ballots of one vote), and `/downloads/`
offers a CSV file per table with a data dictionary and the terms of reuse. The site's own compilation of the data
is offered under CC BY 4.0 (the owner's choice of 25 December 2026; `LICENSE-DATA.md` says what that covers and what
it does not; another deployment names its own licence with `DATA_LICENCE_NAME`). The code is under the MIT licence (`LICENSE`, the owner's choice of 26 December 2026).

Search and topics (work item 23): `/search/` searches the Dutch title of every stored dossier and the stored
paragraphs of the texts, and lists passages: the paragraph with the words marked, its language as stored, the dossier
and document, a link to the paragraph on the document's text page, and the standing warning when the version of the
text in that document was found by software. Several words must all be present, quotation marks keep a phrase, a minus
sign excludes, OR in capitals joins alternatives; results can be narrowed by language, by the type printed for the
main document and by the printed status, and are paged. Where titles and texts are searched together the first ten
titles come before the paragraphs, with the number of titles that match and a link to all of them. Every page opens
with what is searched and what is not, with figures counted from the database. On PostgreSQL it uses a full-text index
per paragraph in the configuration of the paragraph's language (`manage.py build_search_index` fills it; the page says
when it is not complete). That index does not hold a language's very common words (de, het, le, la): the page says in
which places such a word was left out, and refuses a query that excludes one with a minus sign or holds nothing else
where it is searched. On SQLite it is a simple search for letters, labelled as such with its limits.
The stored text of amendment sheets (work item 24) is searched too: a passage from a sheet shows the type the dossier
page prints for the document and the label "amendment sheet: proposed wording and its justification, not the text of
the bill", and the statement at the top says how many of the listed sheets are searched and how many are not yet.
`manage.py import_texts 56 --scope main` extends the text step to the main document of every dossier, bills first, so
that pending bills become searchable; it was run in full for legislature 56 on 25 December 2026 and stored 1,516 main
documents (see "Verified"). `/topics/` lists the Eurovoc main
descriptors the Chamber prints on dossier pages, as printed, with a page per descriptor; nothing is translated, merged
or assigned by software, and the page says how many dossiers print none.

Follow (work item 27): what the refresh records can be followed from a feed reader, without an account or an e-mail
address. `/changes/feed/` is an Atom feed of every recorded change (`?kind=` narrows it to one kind), `/d/<code>/feed/`
of one dossier and `/topics/<descriptor>/feed/` of the dossiers that print that Eurovoc main descriptor, with the share
of dossiers that print one stated in the feed. Each holds the newest 100 changes. An entry's title names the dossier
and what changed with the values as printed; its summary gives the value before and after, the dossier title as
printed, the time this site noticed the change (said to be that, not a date of the Chamber), a link to the dossier
here and the official address of the source; a version found by software says that no editor checked it. A reader
that asks again is answered "not modified" unless something changed. The addresses in a feed come from the setting
`SITE_URL`, never from the request; without it the feeds are offered in debug mode only. The overview of a dossier,
a topic page and `/changes/` link their feed and name it in the page head; `/changes/` says what a feed is. A
dossier an editor prepared is not offered as a feed, because the refresh does not read it again; its pages say so.
A stored character that XML does not allow is given as U+FFFD in a feed instead of failing it. There
are no feeds per member. Nothing has been recorded yet outside tests (the local database holds no change event), and
no feed reader has been pointed at the feeds.

Deployment kit (work item 21): **the site is not deployed and no server exists**; the owner has not chosen where
it runs. The repository holds what makes a first deployment a short, checked sequence: a stack for one server
(`docker-compose.prod.yml`: the application behind Caddy, which obtains its certificate by itself, PostgreSQL 16,
only the proxy reachable from outside, logs kept 14 days), nightly encrypted backups off the server with restic and
a restore that is tried (`docs/deploy/backup.sh`, `docs/deploy/restore.sh`), a smoke test of a running site
(`docs/deploy/smoke-test.sh`), `manage.py deploy_check`, which refuses to call the site ready while something
required is missing, a numbered runbook (`docs/DEPLOYMENT.md`, "First deployment on a server") and a page for the
person who runs the site (`docs/OPERATIONS.md`). Each part was run as far as a laptop without Docker allows (see
"Verified"); nothing ran on a server. The automatic checks on GitHub start the stack, without data. Open,
and the owner's: the host, the domain name, the storage for the backups, the check-in monitor and the contact
address sent to the Chamber's site. The reader test planned with this item was skipped by the owner's decision.

## Run it (Windows, uv)

```powershell
uv sync
$env:DJANGO_SECRET_KEY = "dev-only"; $env:DATABASE_URL = "sqlite:///var/dev.sqlite3"   # SQLite only for local trials
uv run python manage.py migrate
# The manifests read copies of the official pages from var/inbox/ (not committed; see "Source files").
uv run python manage.py import_case 55K3719 --offline
uv run python manage.py check_case 55K3719
uv run python manage.py runserver        # then open http://localhost:8000/
uv run python manage.py test tests
```

Live import (allowlisted Chamber hosts only, one request per 5 seconds): `import_case 55K3719` without `--offline`.
Production uses PostgreSQL: `DATABASE_URL=postgres://user:pass@host:5432/name`. A missing or unsupported value stops
startup; there is no fallback database. For anything reachable from the internet set `DJANGO_HTTPS=1` and a long
random `DJANGO_SECRET_KEY` (see `.env.example`).

## Source files

Official acts carry no copyright in Belgium, but the web pages are not redistributed here. `var/` is ignored by git.
Each manifest in `manifests/` names the official URL of every source and the local copy under `var/inbox/` with the
time it was taken. To rebuild `var/inbox/`, download each URL named in the manifest once, by hand or with a live import.

## Container and CI (run on GitHub, not on the authoring machine)

`docker compose up --build` needs a `.env` copied from `.env.example`. `docker compose run --rm import import_case
55K3719 --offline` imports from `./var/inbox`. `.github/workflows/ci.yml` runs migrations on a clean PostgreSQL,
checks for schema drift, runs the tests, runs Django's deployment checks, builds the image and starts the stack.
These checks first ran and passed on GitHub on 2026-12-24 (see "Verified"). Work item 21 added steps that have not
run yet: shellcheck on the deployment scripts, the smoke test against the stack, the stack for a server
(`docker-compose.prod.yml`) started behind its proxy with a certificate the proxy issues itself, and an update of
that stack after which the tool container must hold the new file. Docker is not
installed on the authoring machine. A server is set up as `docs/DEPLOYMENT.md`, "First deployment on a server",
describes.

## Layout

`sources/` manifest, bounded fetcher, snapshot archive, dossier-page parser, importer, the bulk page step and the re-parse of stored pages (`import_legislature`, `reparse_pages`), the scheduled refresh with its record of changes and of runs (`refresh.py`, command `refresh`) and its check-in client (`checkin.py`), commands ·
`legislation/` document text (`pdftext.py`, with `pdfdeclared.py` for the text a PDF declares for its glyphs and `pdfglyphs.py` for glyphs that give no letter but still tell what they are), the comparison of two versions (`diffing.py`; since work item 19b it takes the stored line ends of each paragraph as evidence), the amendment reader (`amendments.py`), the bulk text step (`import_texts`, with `--scope main` for the main document of every dossier; the refresh reads one document through its `read_document`), the bulk amendment step (`bulkamendments.py`, command `import_amendments`), the search index (`searchindex.py`, `build_search_index`), and the readers of the discussion of the articles (`sections.py` the printed parts of a main document, `passages.py` article headings and passages, `reports.py` committee reports, `discussion.py` what is stored and whose numbering it follows, `bulkreports.py` with the command `import_reports`) · `proceedings/` plenary reports and votes: the reader of a case file's report (`report.py`), the reader of every vote of a report (`votereader.py`), the Chamber's list of sittings (`sittinglist.py`) and the bulk vote step (`bulkvotes.py`, command `import_votes`) · `reader/` pages, the stored paragraph counts and the overview of a legislature (`build_change_summary`, `coverage`, `sample_comparisons`), the search (`search.py`), the topic pages (`topics.py`), the pages of recent changes (`recent.py`) and the Discussion pages with the line under a changed paragraph (`discussion.py`, command `read_discussion`) ·
`manifests/` curated cases (TOML) · `tests/` · `docs/` (`DEPLOYMENT.md` with the runbook of a first deployment, `OPERATIONS.md` for running the site; `docs/deploy/` holds the proxy's settings, the backup, restore and smoke-test scripts, the 14-day rule of the journal, and the systemd units and timers of the nightly refresh, the backup and the report purge) · `openspec/` specifications and change history.
`docker-compose.yml` the local stack, `docker-compose.prod.yml` the stack for a server · `reader/findable.py` what search engines are told (`SEARCH_ENGINES`, robots.txt, sitemap, main addresses) · `reader/readiness.py` the readiness checks behind `manage.py deploy_check` · `parliamentgit/healthcheck.py` the container's health check.
`crosscheck/` each extraction step done a second and third way by program (`bounds.py`, `pdfwords.py`, `facts.py`, `counts.py`, `sheets.py`, `signatories.py`; for the votes of a sitting `votes.py` and `sittings.py`), the rules of each check, one file each, with its tolerances, rules version and reason classes (`rules/`), the outcome every check shares and the rules it must keep (`outcome.py`), the loop and the totals (`runner.py`, command `cross_check`) and the text the page shows about each method (`about.py`); the page itself is `reader/checks.py` ·
`people/` the person lookup: the reader of the member register (`register.py`, command `read_register`), the rules that join a printed name to one person (`names.py`) and the roster with the stored outcome of every printed name (`roster.py`, command `match_names`) ·
`releases/` numbered releases, the JSON interface with its paged lists (`lists.py`) and the CSV downloads (`datasets.py`, `downloads.py`); references are built in `reader/citation.py`.
`LICENSE-DATA.md` the licence of the site's own compilation of the data (CC BY 4.0) and what it does not cover.

## Verified

2026-12-24, work items 1–2: 64 tests pass on SQLite in memory; the saved official page of 55K3719 imports to
5 Chamber documents and 1 Senate document with 10 calendar lines, `check_case` passes, and a second import reuses
the snapshot; the saved page of 55K3469 parses (5 documents, 7 authors on the amendment sheet); Django's
deployment checks pass in public mode.

2026-12-24, work item 3: 73 tests pass; the five saved PDFs of 55K3719 are read (French, Dutch and, on document
001 page 3, German columns) and the five passages pinned in the manifest are found on the stated page and in
the stated language. Three blocks of the amendment sheet stay "language not determined" (two signature lines
and a print number), as intended.

2026-12-24, work item 4: 83 tests pass; on the saved amendment sheet 55K3719004, amendment 1 (Van Quickenborne,
printed "(retiré)" / "(ingetrokken)") and amendment 2 (Loones) are read with target, instruction, proposed text
and justification in both languages, both sponsors link to the authors listed on the dossier page, and no
review item is raised. The review desk was exercised only through tests, not in a browser.

2026-12-24, work item 5: 95 tests pass; the saved report of plenary sitting 304 (2 May 2024) is read with 172 vote
markers and 72 annex blocks, all counts agreeing; for dossier 55K3719 the application stores vote 71 (0 yes, 99
no, 27 abstentions) on amendment 2 and vote 72 (70, 23, 29) on the whole text, records Sander Loones under "no"
in vote 71 and under "abstained" in vote 72, and records the chair's sentence that amendment 1 was withdrawn. The
report of sitting 272 also parses (16 votes). Not read: votes by show of hands and adoptions without a vote.

2026-12-24, work item 6: 100 tests pass; the five documents of 55K3719 are stored as XML valid against
`legislation/schema/document.rng` and rendered by `legislation/xslt/document.xsl`; documents 003 and 005, which
only say that the adopted text is the one in document 001 page 3, link there. A reference split across two
printed lines would not be recognised.

2026-12-24, work item 7: 114 tests pass, including a synthetic suite that pins the marking for each kind of
edit. For 55K3719 the three versions (transmitted, adopted in committee, adopted in plenary) are one text by the
documents' own statements, and the page says so; a real difference between versions has so far been shown only
on generated test documents. The page was checked through the test client, not in a browser.

2026-12-24, work item 8: 121 tests pass. `manage.py publish_release 55K3719 --note "..."` froze release 1 of the
pilot case in the local development database (37 kB of JSON: 6 documents, 2 amendments, votes 71 and 72 with all
names, 3 decisions); its page `/r/1/d/55K3719/` and `/api/v1/releases/1/` were read back through the test client.
Releases live in the database: a real deployment publishes its own.

2026-12-24, work item 9: 129 tests pass. The second case, dossier 55K3469, was imported live from dekamer.be by
the application's own fetcher (seven requests, five seconds apart, 46 seconds; first live run of that route) and
passes its nine expectations. Its comparison of the bill as introduced with the text adopted in committee shows,
in Dutch, 31 paragraphs changed, 9 added, none removed and 23 unchanged; the nine added paragraphs are the nine
paragraphs proposed by amendment 1. Vote 14 of plenary sitting 272 (126 yes, 0 no, 0 abstentions) is linked to
the whole text. No speaker was read for this bill in that report. Hyphens at line ends stay visible in compared
text ("ge-bruik").

2026-12-24, work item 10: 130 Python tests and 5 front-end tests pass. The comparison page was opened in Chrome
against the local development server for dossier 55K3469: the view controls appeared, "only changed" and "later
text only" hid what they should, switching the language replaced the result without a page load and the controls
counted again (38 changed paragraphs in French), and the console showed no errors. This is the first check in a
real browser; other pages and other browsers were not opened. Deployment procedure and its unverified parts:
`docs/DEPLOYMENT.md`.

2026-12-24, after an independent review of work items 5 to 10: twelve reproduced defects fixed, eight tests
added, 138 Python tests pass. The local database was rebuilt from empty; both cases import and pass their checks,
21 pages answer, no review item is open. Known and not fixed: when a parser is corrected, ballots already stored
from an unchanged report are not re-read; removing a report from a manifest leaves its decisions in place; a
review item an editor settled keeps that status when its message later changes. In all three cases, empty the
case's records before importing again.

The folder `private/` (not in the repository) holds the owner's working notes: decision files and the raw research
behind the plan.

2026-12-24, first run of the automatic checks on GitHub (run 51584770866): all three jobs passed. This is the
first time the migrations and the 138 tests ran on PostgreSQL, the first build of the container image, and the
first start of the compose stack (the site answered on `/healthz`). Importing a case inside the containers and
the public profile with TLS remain untried.

2026-12-24, selecting a change: every marked change on the comparison page is a link; selecting it shows the wording
before and after, where both are printed, which tabled amendment proposes the added wording, the plenary decisions
stored for that amendment, and the same paragraph in every version. Checked: 150 tests pass on SQLite; on the real
bill 55K3469 (Dutch, bill to plenary text) all 121 changes open, and 7 of them match amendment 1 by text; in Chrome
the detail opens beside the comparison, the selected change is outlined, focus moves to the detail, no console
errors. Not checked: other browsers, a screen reader, French. Limit by design: a match shows where wording was
proposed; the site does not read committee votes and never says an amendment caused a change.

2026-12-24, corrections log and report form: a reader can report an error from any page (footer link carries the
page address); editors settle reports at the review desk and publish corrections at `/corrections/`. An independent
review of the first version found 18 points; all confirmed ones are fixed (who receives the report and how long it
is kept is stated on the form; old reports are deleted by `purge_reports`; the reply address cannot outlive a
settled report, enforced by the database; oversized posts are refused unread; errors are tied to their fields).
Checked: 176 tests pass on SQLite. Not checked: the form in a browser with a screen reader, the notice by a
lawyer, the daily job on a server. The form stays closed until `SITE_CONTACT` is set.

2026-12-24, timeline in lanes: one row per day, one column per place of the procedure. Checked: 178 tests pass on
SQLite; in Chrome the real bill 55K3719 shows Senate, committee and plenary entries in their columns. Not checked:
a narrow screen in a real phone browser, a screen reader.

2026-12-24, whole legislature: `manage.py import_legislature 56` read the dossier page of every number of the
current legislature from the Chamber's site, one request per five seconds, in 2 h 48 min. Result: 1,961 dossiers
with about 5,300 documents; 59 numbers have no page (the last dossier is 56K1980). Four pages were first unreadable,
all for one reason (the main document is printed as "(niet beschikbaar)" with no PDF); the parser now accepts
that, and a second run read those four; stored pages were not fetched again, but numbers without a page are asked
again on every run (about 100 requests, 8 minutes, for a full re-run). The start page lists them fifty to a page with a
filter. Checked: 201 tests pass on SQLite; two independent review rounds raised 31 points, all handled. Not checked: the
command inside the containers, the list on PostgreSQL with this many rows, whether a number "without a page" has
a French page only. Votes, text versions and members' pages for these dossiers are not built yet.

2026-12-24, members: a list of members and a page per member, built only from the author lines of dossier pages
and identified by the Chamber's own key. In legislature 56: 150 members; 912 of 11,079 author lines are printed
without a profile link (the Chamber links only people who are a member when the page is read), so former members
and ministers have no page. Reports are listed as reports (the Chamber prints the rapporteur as author), parties as
printed without dates, every figure counts documents. Checked: 211 tests pass on SQLite; the pages on the real
data in Chrome; the profile link for two kinds of key. Not checked: the pages on PostgreSQL with this many rows, a
screen reader, a phone.

2026-12-24, texts of bulk dossiers: `manage.py import_texts 56 --limit 50` fetched, from the live site at one request
per five seconds, the PDF of the main document and of every adopted text of the first 50 dossiers of legislature 56
that list an adopted text: 159 documents in 21 minutes, 158 stored (2,731 pages), 1 refused because it has 645 pages
(the limit is 600; its PDF is kept), no failed request. After the extractor changed (0.2 removes control characters)
a second run rebuilt all 158 from the archive without a request. The pages of 56K129 and its three texts answer on
the local SQLite copy. 248 tests pass on SQLite in memory; an independent review raised 29 points, each checked by a second reviewer and all handled. Eight of the 158 texts are mostly budget tables whose
cells have no determinable language. Not checked: the command inside the containers and on PostgreSQL; two
commands writing at once on PostgreSQL (the row lock that orders them was reasoned, not run); the remaining 330
dossiers with an adopted text (about 1,100 PDFs); the local database grew from 9 MB to 90 MB for these 50 dossiers,
so expect several hundred MB for the legislature. Text versions for these dossiers came with the next entry.

2026-12-24, versions found by software: `manage.py find_versions 56` on the 177 stored texts of 57 dossiers stored
164 versions in 55 dossiers (44 of them a document's own statement that its text is the same as another's); 52
dossiers have two or more versions and a comparison page, each marked as found by software and not checked by an
editor. Every one of those pages was opened in Dutch and in French on the local SQLite copy (none failed, the
slowest took half a second). No version for 13 documents: four pointing to a document in which none was found, four
main documents of kinds not handled (two budgets, a committee of inquiry, a revision of the Constitution), four
adopted texts that are tables or too long, one statement naming no single document. An independent review read the
found versions against the documents and raised 34 points, all confirmed by second reviewers and handled: among
them a French last article dropped in seven government bills and one bill that started at its third title; the 14
government bills held now start and end at the same articles in both languages. 287 tests pass on SQLite in memory.
Known and stated on the page: footnotes at the foot of a page are compared with the text, annexes are left out, a
date printed in one block with the last sentence stays in. Not checked: the command inside the containers and on
PostgreSQL; the roughly 330 dossiers whose PDFs are not downloaded yet, where document layouts not seen so far may
be refused or bounded wrongly; no person has read all 52 comparisons from start to end.

2026-12-25, status field (work item 18): in the local database 208 of the 1,961 dossiers of legislature 56 held a
date where the status should be, and none of the 208 had a submission date. Cause, found by reading the header rows
of every stored page: those pages (184 reports, 8 lists, 4 budgets, 6 bills, 6 other documents) print no status row
and print the submission-date row with an empty label, and the parser took the first unlabelled row for the status.
The parser (`fiche-nl-0.5`) accepts a status line only when it has a letter and no digit, and takes a header
date without a label as the submission date only when it equals the filing date the same page prints, with its
label, for the dossier's main document (true on all 208 pages); anything else stops that page with an error.
`manage.py reparse_pages 56 --dry-run` and then `manage.py reparse_pages 56` were run on `var/dev.sqlite3` (SQLite,
no request; the writing run took 21 seconds while the text step was writing to the same file): 1,961 stored pages
parsed, none refused; 208 dossiers changed, each in `status_labels` and `submitted_on` and in no other field; 1,753
unchanged; none skipped. Before and after: dossiers with a date in the status 208 and 0; without a status 2 and
210; without a submission date 211 and 3. The printed statuses kept their counts: HANGEND KAMER 1,284; AANGENOMEN
KAMER 341; VERWORPEN KAMER 43; ZONDER VOORWERP KAMER 38; KANDIDAAT AANGENOMEN KAMER 15; AANGENOMEN KAMER with
BEEINDIGD SENAAT 11, with AANGENOMEN SENAAT 9, with HANGEND SENAAT 1; INGETROKKEN KAMER 7; BEEINDIGD KAMER 1;
BEEINDIGDKAMER 1 (as printed). A second run changed nothing. A full trial on a copy of the database gave the same
figures first. The overviews of 56K1, 56K501 and 56K1379 were opened through Django's test client on the corrected
database: each shows the submission date and "Stored copy read again on 25 December 2026"; 56K1379 kept its texts
and four versions found by software, and its comparison page answers. 305 tests pass on SQLite in memory. Not
checked: the command on PostgreSQL and inside the containers (the tests run on PostgreSQL only on GitHub); the
French page or the Chamber's full record of an affected dossier, since no page was fetched for this item, so "the
unlabelled date is the submission date" rests on the labelled filing date of the main document on the same page;
pages of other legislatures than the two cases of legislature 55. The status is still not shown on any page of the
site; it is in the release JSON, where a dossier whose page prints no status has an empty list.

2026-12-25, status field, after an independent review (work item 18): the review raised five points, each
reproduced first and all handled. (1) Rows without a label outside the page header were passed over in silence. A
scan of the 1,961 stored pages of legislature 56 found 79 of the 1,629 procedure stages, on 32 dossiers, whose
closing row prints a remark (53 times "VOOR ADVIES/POUR AVIS", 14 ranges of articles such as "ART. 1-64"), and one
document (Senate document 56S0232001 on 56K229) whose filing-date row has no label. The parser (`fiche-nl-0.6`) now
keeps the remark under its stage and keeps the date as a printed line of that document; it is not stored as a filing
date, because no labelled row of the page says the same. (2) The 208 submission dates read from a row without a
label are marked as such, and the overview, the timeline and the dossier's JSON (`submitted_on_label_printed`) say
it; the list on the start page does not. (3) After a re-parse the overview still names the last day the site was
read ("Last read on ... Stored copy read again on ..."). (4) The log of a re-parse holds one line per dossier
examined, and the design record and the specification now say so. (5) `reparse_pages` for a legislature or a range
of numbers with no stored dossier ends with an error and names no log. What was run: `reparse_pages 56 --dry-run`
on `var/dev.sqlite3` (writes nothing): 241 dossiers would change, 240 in `extra` and one in its documents, 1,720
unchanged, none refused. The writing run was made on a copy of that database taken the same minute, not on
`var/dev.sqlite3` itself: 27 seconds, 241 changed, a second run changed nothing, and `reparse_pages 57` ended with
the error. On the copy afterwards: 208 dossiers marked, 79 remarks on 32 dossiers, one document with the printed
date as a note; statuses, the five kinds of date, 5,293 documents, 11,064 author lines and 4,605 calendar lines as
before. The overviews of 56K1, 56K10, 56K501, 56K1379, 56K96 and 56K229, two timelines and two JSON answers were
opened on the copy through Django's test client. Why a copy: a re-parse rebuilds the versions found by software for
each changed dossier that holds texts (20 of the 241) with the finder of the code that runs it, and
`var/dev.sqlite3` held 1,153 versions found by a newer finder from a branch not merged yet; on the copy the run
replaced 60 of them by 59 found with the older finder. `reparse_pages 56` is to be run on `var/dev.sqlite3` once
both branches are merged (no request, under a minute). 315 tests pass on SQLite in memory. Not checked: PostgreSQL
and the containers; the French page of an affected dossier (no page was fetched, and a web search found no page of
the Chamber that names the row). The stage remarks are stored but not yet shown on a page or exported.

2026-12-25, versions found by software on the whole legislature (`harden-detected-versions`): `import_texts 56`
fetched the remaining texts from the Chamber's site in 3 hours 26 minutes at one request per five seconds: 1,063
documents stored, 177 already held, no request failed; 28 PDFs over the size limit were not fetched, 5 PDFs of more
than 600 pages could not be read (56K0416001, 56K1215001, 56K1531001, 56K1880001, 56K1914001; the command ends with
an error for these), one document has no file. The local database holds the texts of 1,240 documents of 378
dossiers and grew to about 720 MB. `find_versions 56` with finder `stagefinder-0.2` stored 1,143 versions in 358
dossiers (371 of them a document's own statement that its text is the same as another's); 350 dossiers have two or
more versions and a comparison page. No version for 97 documents: 42 point to a document in which none was found
(mostly a bill too large or unreadable), 23 main documents are of kinds not handled (10 changes to the Rules, 6
reports, 3 transmitted drafts, 2 budgets, a committee of inquiry, a revision of the Constitution), 13 are tables or
too long, 10 hold only some articles of the bill, 5 statements name no single document (the Chamber's own misprints,
such as a wrong legislature or dossier number), 2 are later bills of a split, 2 hold several bills under one
heading. First against last version was compared for all 350 dossiers in Dutch and in French on the local SQLite
copy: no error, none slower than three seconds, 78 identical. An independent reading of the versions against the
documents (four reviewers, each report checked by a second one) raised 28 reports, all reproduced; the faults were
in the finder and are corrected, each with a test, and every reported dossier was read again afterwards: a French
last article missing where a bill was signed on the 1st of a month or the French closing line stood further on (7
bills); the French article of four bills giving assent to a cooperation agreement cut after "Assentiment est";
signatures inside the last article of three members' bills; annexes inside three adopted texts; one committee's
articles of three programme laws compared with the whole law; a statement of identity that named pages 36 to 54 of
a text of 87 pages; more than a hundred versions named only "Adopted text" (now 4). 329 tests pass on SQLite in memory. Not
corrected, and visible on comparison pages: a word hyphenated at the end of a line in one printing counts as
reworded; a heading that one printing runs into the first article shows as an added or removed row; where the
French column quotes the Dutch wording of a law, that wording appears twice in Dutch; a block whose language could
not be told appears in both languages. Of the bills a committee split, the document with the lowest number is taken
as the continuation: a rule from the two dossiers seen (56K0743, 56K1236). Not checked: the commands on PostgreSQL
and inside the containers; the middle of long texts, which the readers checked by pattern and at the ends only.

2026-12-25, work item 20 (citations, restoring links, paged JSON, CSV downloads), on a copy of the local database
(1,963 dossiers, 5,304 documents, 1,164,686 stored paragraphs, 1,158 text versions of which 1,152 found by
software, 3 roll calls with 374 ballots, 2 releases), read through Django's test client; nothing was fetched.
References: the cite page of paragraph p1-12 of 55K3719001 gives the five forms (it names no release: see the
review paragraph below); the document page carries a cite link on each of its 71 anchors; both votes of 55K3719 and the vote of
55K3469 have a reference naming the release; a change between two versions of 56K129 that software found is cited
with the words "found by software and not checked by an editor" and "no release holds this". A cite address
without a paragraph or with an unknown parameter answers 400, an unknown paragraph or document 404.
Restoring links: the comparison of 55K3469 with a selected change reopens with that change marked and its detail
shown, on the working address and on `/r/2/d/55K3469/compare/`, which says the texts are frozen; an unknown or
repeated parameter answers 400, an unknown version, an unknown release or another version of the comparison software 404.
Paged lists: the 1,961 dossiers of legislature 56 were read by following `next` at 200 per page (10 requests,
0.2 s, 1,961 distinct codes); a page of 50 takes 0.03 s; the member list has 150 entries (0.16 s); documents, text
versions and roll calls of the two cases answer in under 0.03 s; `page_size=201`, `page=0` and an unknown
parameter answer 400, a page past the end 404. The export of 13 dossiers has the same digests before and after its
code was split into shared parts.
CSV files (rows, seconds from the fastest to the slowest run made, size): dossiers 1,963, under 0.2 s, 0.79 MB · documents 5,304, 0.7 to
1.0 s, 2.19 MB · text versions 1,158, under 0.2 s, 0.32 MB · roll calls 3, under 0.01 s, 3 kB · ballots 374, 0.02 s, 73 kB · paragraphs of
55K3719 609, under 0.05 s, 0.25 MB · paragraphs of 56K714, the largest dossier, 121,511, 3.5 to 4.0 s, 29.2 MB, 5,157 text cells
with the apostrophe that guards against formulas. The paragraphs of the whole collection were streamed without
writing a file: 1,164,686 rows, 411 MB, 38 s (129 s before the rows were read one document at a time); that
file is offered per dossier only. Every file's row count equals the
table's. The downloads page lists 106 columns and says "licence not yet chosen by the publisher".
After review, same day, same copy, again through the test client (nothing fetched):
a reference now names a release only for what the release froze. Of the 535 body paragraphs of the Chamber
documents of 55K3719, 9 name release 1 (the 9 paragraphs of its one version with text of its own, all in document
001; p1-12 is not among them and is cited as a working copy); of the 1,371 of 55K3469, 258 name release 2 (118 in
document 001, 140 in 004); the cite page of such a paragraph says in which frozen version it is. The three roll
calls still name their release (same report digest, same names). The reference of a change whose version is a
pointer (374 of the 1,158 versions) now also cites the document that states the two texts are identical:
for the plenary version of 55K3469 it names document 004, where the text is printed, and document 005, which says so
at p1-14, and lists the official address and digest of 001, 004 and 005, on the working page and under release 2.
Comparison addresses: `/d/56K216/compare/` (one version) answers 200 and the same address with parameters 404;
`row=3_0`, `row=+2`, `row= 2`, `row=0_2`, a full-width 2 and `row=2.0` on 55K3469 answer 404 with no change
selected, `row=2` answers 200 with one; `engine=zzz` without a row answers 404 and says which software runs.
Lists: an unknown dossier or legislature answers 404 as JSON with an `error`; the documents of 56K568 (eleven
Senate documents numbered 001; 9 dossiers have such a group) come in the order of their printed codes, 24
distinct codes over 8 pages of 3. `/downloads/paragraphs.csv?dossier=56K129%0A` answers 400 (it raised an error before).
Timings of this run, three requests each: paragraphs of 56K714 4.9 to 5.2 s (3.5 to 4.0 s in the first run, 3.6
and 5.7 s when a reviewer measured), of 56K530 3.8 to 4.0 s (21.9 MB), of 56K450 3.7 to 4.1 s (22.0 MB), documents
1.0 to 1.2 s; the comparison of 56K909, the dossier with the most versions (7, the last in document 031), restored with a selected change:
2.8 to 3.2 s (the comparison alone 1.3 to 1.6 s, the change detail alone 2.5 to 2.7 s; a reviewer measured 2.1 to
2.4 s), the same for 55K3469 under 0.2 s. A sweep of every dossier with two or more versions, the first version
against each later one in Dutch: 798 comparisons, all answered 200; the 632 that contain a change were reopened
by the address of their first change, all 200 with exactly one change marked; 235 of those involve a pointer
version and each of the 235 references names the stating document; five of the 632 took over 2 s (four of 56K909,
one of 56K1378, the slowest 3.5 s); no server error.
The web service now starts gunicorn with threaded workers, because the default worker is stopped when one answer
takes a reader more than 30 seconds to receive (29 MB on a line of 5 Mbit/s takes about 47 s); this was read in the
source of the pinned gunicorn 27.0.1 and **not run**: gunicorn does not run on this machine.
375 tests pass on SQLite in memory (2 skipped). Not checked: PostgreSQL and the containers, so neither the
threaded workers nor a slow download against a running service (`docs/DEPLOYMENT.md` gives the command to try); a
browser (the copy button was not pressed, and no screen reader was used); download time over a network; the Dutch
and French wording by a native reader. The statement that official acts carry no copyright in Belgium was
confirmed in secondary sources only, so the page cites no article of law.

2026-12-25, work item 19 (change overview): for a dossier with two or more versions the overview and the comparison
page give, per language, the paragraphs of the earliest version that are unchanged, reworded or removed in the
latest one and the paragraphs added, each count a link to the comparison; `/overview/<legislature>/` gives the
coverage, a table of the compared dossiers and the dossiers by printed status; the start page filters by printed
status, type of main document and milestone dates, so that every count opens its dossiers. Every number below was
made on 2026-12-25 on a copy of the local database (`var/wt/dev.sqlite3`, SQLite; `var/dev.sqlite3` itself was not
touched) after the hardened finder of versions was merged: all 1,143 versions of legislature 56 in the copy were
found by `stagefinder-0.2`. Which code counted, as the command prints it: `diff-0.2 stagefinder-0.2 summary-0.2`.
What was run: `migrate` (one new table), then `build_change_summary 56`: 350 dossiers with two or more versions,
700 rows stored (one per dossier and language, 91 seconds between the first and the last stored count), none
refused; a later run wrote nothing ("0 row(s) written, 700 already current, 0 not counted"); `build_change_summary
55` holds 4 rows for its 2 dossiers. As a check, all 352 compared dossiers of legislatures 55 and 56 were counted
again inside transactions that were rolled back: none differed from its stored rows (92 seconds). `coverage 56`:
1,961 dossiers stored, 378 list an adopted text, 350 have a comparison, all 350 found by software and none declared
by an editor, 315 start from the main document (35 start from a later document, and say so), counts stored for 350
in Dutch and 350 in French, no count not made, none waiting. Sums of the stored counts, Dutch: 21,330 paragraphs
unchanged, 9,370 reworded (901 of them only renumbered), 1,222 removed, 3,227 added; French: 21,682, 9,041 (878),
1,236, 3,196. In 63 dossiers the adopted text is the same by the document's own statement; 85 dossiers show no
change at all in Dutch (83 in French). By type of main document, Dutch: 232 WETSONTWERP (18,433 unchanged, 8,040
reworded of which 881 only renumbered, 670 removed, 1,907 added; 47 the same by statement), 70 WETSVOORSTEL (1,960,
935 of which 20, 248, 707; 7), 33 resolutions (430, 352 of which none, 300, 605; none), 15 others (6 VOORSTEL
REGLEMENT, 6 VERSLAG, one BEGROTING, one VOORSTEL ONDERZOEKSCOMMISSIE, one VOORSTEL TOT HERZIENING: 507, 43 of
which none, 4, 8; 9). French: WETSONTWERP 18,719, 7,769 of which 858, 660, 1,862; WETSVOORSTEL 2,065, 862 of which
20, 244, 699; resolutions 392, 367 of which none, 329, 628; the others 506, 43, 3, 7. The order by changed
paragraphs begins, in Dutch, with 56K743 (478), 56K909 (409) and 56K1256 (381). These sums are not a finding:
nobody has read the comparisons, see below. Annexes: nothing was held back. The count refuses a dossier in which a
version found by software still holds the heading of an annex after its last article; the finder now ends a version
at the headings "Bijlage" and "Annexe" it knows, and none of the 772 stored versions of legislature 56 that hold
text of their own has, in either language, a paragraph that opens with one of these words. The four dossiers whose
adopted text was seen to run on into an annex before the finder was hardened (56K963, 56K981, 56K1750, 56K1149)
were looked at where their adopted text now ends: the next block is the heading of the annex, and all four are
counted (56K963 in Dutch: 256 unchanged, 238 reworded of which 56 only renumbered, 7 removed, 127 added). 18 stored
versions end right before an annex heading the finder knows; in one of them (56K1634, document 004) article
headings follow that heading, and they belong to a regulation printed as the annex. The refusal is kept for what
the finder does not end a version at: of 394 short blocks that open with "Bijlage" or "Annexe" in the documents
that hold a version, 39 have a form its pattern does not match ("Bijlage Europees reparatie-informatieformulier –
Artikel XIV.1", "Bijlage B bij de wet van ...", "Annexe(s)", "bijlage" in lower case); in the stored documents all
of them stand outside the versions, and in a members' bill or a resolution the finder looks for the date and the
signatures only. Where bills stop, legislature 56, counted again on the same copy: HANGEND KAMER 1,284 (786
WETSVOORSTEL, 394 resolutions, 14 WETSONTWERP), AANGENOMEN KAMER 341 (225 WETSONTWERP, median 56 days from
submission to the Chamber vote; 67 WETSVOORSTEL, median 105 days; 34 resolutions, median 228.5 days), no status
printed 210, VERWORPEN KAMER 43 (median 315 days), ZONDER VOORWERP KAMER 38, KANDIDAAT AANGENOMEN KAMER 15,
AANGENOMEN KAMER + BEEINDIGD SENAAT 11, AANGENOMEN KAMER + AANGENOMEN SENAAT 9, INGETROKKEN KAMER 7, and three
labels with one dossier each; four dossiers print a vote dated before the submission date and are named on the
page. Through Django's test client on the same copy: the overview in 0.2 seconds, with no list of dossiers that
were not counted; each of the 364 count links of "where bills stop" opened a list of exactly the number shown; the
blocks of 56K1379, 56K963, 56K981, 56K1750, 56K1149, 55K3719 (a true zero by statement) and 55K3469 show counts and
name the three code versions. `sample_comparisons 56` drew 30 of the 350 (seed 2026: 20 WETSONTWERP, 6
WETSVOORSTEL, 3 resolutions, 1 report) into a new checklist kept outside the repository: the same 30 dossiers as
the draw made before the finder was merged, each with the same counts in both languages; three of them now carry
the label printed on the cover of their adopted text. Spot check, made before the finder was merged and not
repeated since (the counts of these eight dossiers are the same now): for 8 of the 30, the first and last
paragraphs of both versions and a selection of the changed paragraphs were read in Dutch against the stored text
blocks around them (not against the PDFs). In all 8 both versions started and ended where the text does. Six looked
right (56K1550, 56K1319, 56K1822, 56K1213, 56K572, 56K931). In 56K481 a few paragraphs are counted as reworded
because a word is split differently ("duur zame"). In 56K1754 the introduced text is stored with chapter heading,
article number and sentence in one block and the adopted text with each apart, so unchanged text is counted as
reworded or added. The same reading found that the heading of a renumbered article ("Art. 61 (vroeger art. 51)")
was counted as an added paragraph; the comparison now joins such a heading to its article (`diff-0.2`, which
changes the comparison page as well) and the counts tell "only renumbered" apart. After work item 20 (citations,
paged lists, CSV files, comparison under a release) was merged, the branch was set on top of it and checked on the
same copy: the export of 55K3719, 55K3469, 56K963 and 56K1379 has the same digest under the code of the main branch
and under this branch; 21 addresses of the interface (the index, both releases as JSON and as pages, the paged
lists, the download page and five CSV files) answer byte for byte the same; the working copy of a dossier differs
only by the added list `change_summary`; the comparison under a release differs only by the name of the comparison
software and shows no stored counts, which are of the working copy (a test holds that); every count link of the
blocks of 56K963, 56K1379, 55K3719 and 55K3469 and the 50 comparison links of the first page of the overview
opened. No paged list and no CSV file carries the counts. 438 tests pass on SQLite in memory (2 skipped). The first
tests were written before the code but not run in a failing state first; instead the code was broken on purpose and
each time tests failed, again after the finder was merged (six ways, among them the refusal switched off, a heading
before a further article refused, and the finder no longer ending a version at a bare "Bijlage"). Not checked:
PostgreSQL and the containers (CI runs them); a browser, a keyboard or a screen reader; the 30 comparisons by a
person, which decides whether any total may be published; the French side of the spot check; a comparison page, the
JSON of a dossier and the refusals on this copy (the tests cover them); whether an annex that has no heading, or a
heading the software does not take for one, stands inside a stored version (such an annex is counted as text, and
nobody has looked for one); whether every main document printed WETSONTWERP is a government bill (the one stored
bill sent on by the Senate, 55K3719, is printed OVERGEZONDEN ONTWERP and gets no gloss).

2026-12-25, change overview, after an independent review (work item 19): the review raised six different points
(eight findings, two of them made twice), each reproduced first and all handled. (1) The stored paragraph counts,
with the time of the count, were part of the export that `publish_release` hashes, so counting again made an
unchanged dossier publishable as changed. They are now in the working-copy JSON of a dossier only
(`change_summary`), not in a release; on the copy of the database, deleting and remaking the counts of 55K3719
inside a transaction that was rolled back left the digest of its export the same, and neither stored release holds
the counts. (2) A paragraph that opens with a reference to an article ("Artikel 12 van dezelfde wet wordt
opgeheven.", "Artikel 81 is van toepassing ...") was taken for a renumbered heading; an opening "Artikel N" is now
a heading only when no lower-case word follows it. The review found one such pair, in 56K963. (3) The pages said
"annexes are left out" beside counts that included an annex. A version found by software in which a heading
"Bijlage" or "Annexe" stands after the last article is now not counted: the dossier shows the reason instead of
numbers and is named under the table of the overview, and the pages say that annexes are meant to be left out and
that an annex the software does not recognise is counted as text. When the rule was written it held back the four
dossiers named in the entry above. The finder merged since (`stagefinder-0.2`) ends a version at those headings
itself, so the four are counted and the rule holds back no dossier of legislature 56; it stays for the headings the
finder does not end a version at, the tests now use such headings (a heading the finder knows is tested as ending
the version), and the pages add that a version ends where the software recognises the heading of an annex. (4) and
(5) The specification said that any unknown filter value on the start page is refused and that dossiers are never
ranked; it now says what the code does: an unknown milestone or an oversized value is refused, a status or type
that no dossier prints gives an empty list, and ordering the table by changed paragraphs on request is an order of
rows, not a score. (6) `build_change_summary` for a legislature of which nothing is stored ends with an error and
writes no log, and `sample_comparisons` says which of three reasons applies when it cannot draw. The coverage, the
sums and the code versions that counted are those of the entry above, made after the finder was merged; the figures
this entry gave before were made with the older finder and are replaced by them. Each fix was broken on purpose
when it was made, and tests failed every time. Not checked: PostgreSQL and the containers; a browser; how many
versions run on into an annex that has no heading the software takes for one or has articles of its own (those are
still counted as text, and nobody has looked for them); the 30 comparisons by a person, which still decides whether
a total may be quoted. Seen and left alone: the two stored releases already differ from the working copy by fields
that earlier work items added to the export (the origin and finder of a version, the note on an unlabelled
submission date), so publishing either dossier again would make a new release; that predates this item.

2026-12-25, work item 22 (scheduled refresh, `manage.py refresh`): 487 tests run on SQLite in memory (485 pass, 2 skipped), 49
of them new in `tests/test_refresh.py`, all offline against a stand-in for the site. Run on a copy of the local
database (SQLite, 1,961 dossiers of legislature 56, highest number 56K1980):
the rule for final dossiers gives 347 final (240 `AANGENOMEN KAMER` with a Gazette date, 43 `VERWORPEN KAMER`, 38
`ZONDER VOORWERP KAMER`, 11 and 8 adopted with `BEEINDIGD SENAAT` and `AANGENOMEN SENAAT`, 7 `INGETROKKEN KAMER`) and
1,614 not final (1,284 `HANGEND KAMER`, 210 without a printed status, 102 adopted without a Gazette date, 15
`KANDIDAAT AANGENOMEN KAMER`, 1 `BEEINDIGD KAMER` and 1 `BEEINDIGDKAMER` (printed without a space), 1 adopted and pending in the Senate). With the default of 600
requests a night, 25 go to numbers that are not stored and 575 to stored pages, so every open dossier is compared
again within 3 nights. A check that writes nothing, over all 1,961 stored pages (83 seconds): the stored copy read
with the current parser gives the stored records for every one, the counts of documents and calendar lines add up
for every one, and comparing a dossier with itself gives no change for any.
One live trial, 13:02 to 13:03 UTC, `refresh 56 --max-requests 20 --stop-after-missing 8`: 20 requests in 97
seconds, one every five seconds. 13 numbers that are not stored were asked for (1908, 1909, 1944, 1963, 1967 and
1981 to 1988) and none has a page: no new dossier above 56K1980 since 24 December. The 7 stored dossiers compared
(56K1, 2, 3, 4, 8, 10 and 11, the ones read longest ago) were all unchanged by content digest. Afterwards the
database held the same 3,220 snapshots and 2,412 import runs as before, no change event and no review item, one
run record (end, 20 requests, no error) and the time of comparison on those 7 dossiers; the command ended without
an error and its log has 20 lines. Opened with Django's test client on that database: `/changes/` (200, "0
changes"), `/changes/latest/` (200, "compared 7 dossier pages ... found no change"), `/changes/?kind=x` (400),
`/d/56K1/` (200, "Compared with the official site and found unchanged on 25 December 2026"), and the list of
runs on the review desk (200, the one run).
**Not seen on real data: a change.** No real page had changed, so the path from a changed page to its records and
change events, the text step and the version finder inside a refresh ran only in the tests, on built pages. Not
run: PostgreSQL and the container outside the automatic checks, the systemd unit and timer (`docs/deploy/`, there
is no server), a check-in to a real monitoring service (none is chosen; the client was tested against a stand-in),
a browser. The count of changed paragraphs (work item 19) was merged while this item was built; the branch was
set on top of it, a test now lets a refresh count the two versions of a built dossier with that code (2 rows, one
per language), and the pages above were opened again on the database copy after its migration. On real data that
step has not run inside a refresh either, for the same reason: no run wrote a dossier. Plenary sittings held since
the last run are not looked for.

2026-12-25, work item 22, after an independent review of the branch (no request to the Chamber's site was made for
this): 503 tests run on SQLite in memory (501 pass, 2 skipped), 64 of them in `tests/test_refresh.py`. What the
review found and what changed: (1) a page that failed or could not be read kept its place at the head of the
queue, so five or ten such pages would have ended every nightly run before any other open dossier was compared;
the time of a failed attempt is now stored (`Dossier.page_failed_at`, migration `sources.0006`) and such a page goes
to the back like one that was compared. (2) The count of changed paragraphs is made right after each dossier is
written instead of at the end of the run, and a run first makes the counts that a run that did not complete left
(`RefreshRun.completed`, same migration). (3) An error nobody foresaw while one dossier or one document is handled
stops that dossier or document, with a review item, instead of the run. (4) The check-in address is also refused
when it names a source host with a closing dot or a name under it. (5) `/changes/latest/` says when the last run did
not finish, is paged by fifty, and both pages answer HEAD requests; only what the source printed is marked as Dutch
in the tables. (6) Items the refresh opens for a failed step are left out of a dossier's public JSON and of releases.
(7) The command prints the number of runs for a full round only for a run that used its whole limit.
Checked on real pages without the site, on a scratch copy of the database copy (1,961 dossiers, 1,614 not final):
four runs of `refresh 56` with the default limits against a stand-in that served each stored page as stored, except
that the ten dossiers first in the queue (56K13 to 15 and 19 to 25) answered with a page the parser refuses on every
night and one page (56K1653, which has two versions) printed `AANGENOMEN KAMER` in place of `HANGEND KAMER`. Night 1:
35 requests, stopped on "10 pages in a row could not be read". Nights 2 and 3: 600 requests each, 575 stored pages
each, none of the ten. Night 4: 489 requests, the remaining 454 pages and then the ten again, stopped on the same
message. All 1,604 other open dossiers were compared in those four nights. (The review had run the same kind of
check before the change, with ten other dossiers: those ten were then the only stored pages asked for, on each of
three nights.) The changed page gave one "status changed" event with both
values and the two count rows of its dossier were made in the same run; snapshots went from 3,220 to 3,231 (ten
copies of the refused page, one changed page) and import runs from 2,412 to 2,413, all in the scratch copy, whose new
files went to a scratch folder and not to the archive. The change in that page was made for the test, so a change
made by the Chamber has still not been seen. On the database copy itself only `migrate` was run (`sources.0006`):
its one run record is marked as completed, and it still holds 3,220 snapshots, 2,412 import runs, no change event
and no review item.

2026-12-25, work item 23 (texts of pending bills, full-text search, topic pages), on the copy of the local database
`var/wt/dev.sqlite3` and, for the PostgreSQL part, on a PostgreSQL 16.2 started on the same laptop for this check
(an embedded build without contrib modules; not the production machine and not a container).
Tests: `manage.py test tests` passes with 508 tests on SQLite (19 skipped: 17 need PostgreSQL and say so, 2 from
earlier items) and with 508 tests on that PostgreSQL (7 skipped: 5 are for the simple SQLite search, 2 from earlier
items); `makemigrations --check --dry-run` reports no changes on both. Seven rules were broken on purpose one at a
time (headers and footers searched, the "titles only" choice ignored, stored text printed unescaped, an empty
descriptor listed, the earliest instead of the latest calendar line, the order of bills, the limit on requests) and
tests failed every time. Migration `legislation.0007` applied to the local copy (a 935 MB SQLite file) in under 8
seconds including the start of the program, and to an empty PostgreSQL database with all earlier migrations in 2.4 s.
Live trial of the text step, the only requests made: `manage.py import_texts 56 --scope main --limit 15`. It announced
1,614 main documents to obtain (347 already current), 1,558 of them to be requested, 5 in the archive, 47 listed
over 8 MB and 4 without a file. It made 15 requests at one per five seconds, 101 seconds from the first to the
fifteenth (7.2 s each; the whole run took 118 s), none failed, and stored 15 texts: 14 members' bills and one
government bill of 244 pages (56K1958), 391 pages and 6,889 paragraphs and page headers together, dossiers 56K1980
down to 56K1956. The 5 archived PDFs could not be read (613 to 713 pages; the limit is 600) and stay reported, so the
command ended with an error, as it does whenever a document could not be read. Stored texts went from 1,250 to 1,265
and dossiers with text from 380 to 395 of 1,963. The full run was not made: a plan computed afterwards without a
request counts 1,543 requests and estimates 185 minutes.
Search on SQLite (the simple search), each query three times through the page with Django's test client, 1,171,575
stored blocks: `flexi-job` 608 passages in 0.7 to 1.0 s; `dierenwelzijn` 56 in 1.0 to 1.2 s; `"koninklijk besluit"`
more than 1,000 in 0.2 s; `pension OR pensioen` more than 1,000 in 0.3 to 0.4 s; `tijdelijke werkloosheid overmacht`
3 in 0.8 to 1.1 s. None came near three seconds, so the simple search was not restricted further; it reads the text
as stored, and the same scan with line-end hyphens joined took 2.8 s, which is why it does not join them.
Search on the local PostgreSQL: the eight tables the search reads were copied from the SQLite copy,
`manage.py build_search_index` indexed 1,265 document texts and 1,087,328 paragraphs in 54 seconds (502,978 in the
configuration "simple", 300,429 french, 283,750 dutch, 171 german); the index table with its GIN index took 278 MB
(the GIN index 43 MB) next to 384 MB for the block table. The same five queries took 0.07 to 0.14 s (`flexi-job` 498
passages, `dierenwelzijn` 56, the two broad ones more than 1,000, the three words 3), and the common word `wet`
0.2 s; the query plan read the GIN index. `flexi-job` finds fewer passages there than the simple search because
paragraphs without a determined language match the exact word only. Ordering by a rank divided by the length of the
paragraph put one-word headings first on the real texts, so the plain rank is used. These timings say nothing about
the production machine.
Topics: `/topics/` lists 106 main descriptors printed on 738 of the 1,963 stored dossiers (38%), in 0.04 s on SQLite
and 0.01 s on PostgreSQL; the page of a descriptor with many dossiers (ECONOMISCH BELEID, 68) took
0.05 s, so the descriptor stays in the stored page record and no column was added.
Not checked: the production PostgreSQL and the containers; a browser and a screen reader (pages were read as HTML
from the test client); the `unaccent` extension, which is not used (accents count, the page says so); the full run of
the text step; the relevance of the ranking beyond the queries above. No JSON form of the search was built.

2026-12-25, pending texts and search, after an independent review (work item 23): the review raised nine findings.
Each was reproduced first on the code as it was (the search ones on the same PostgreSQL 16.2 copy and SQLite copy as
the entry above, the two on the text step in tests), and all nine were real and are fixed. Nothing was fetched.
(1) An excluded word that the index of a language does not hold was dropped without a word: on the PostgreSQL copy
`pensioen -het` in Dutch paragraphs listed the same passages as `pensioen`, the first ones holding "het".
(2) With only such words wanted, the exclusion was all that was left: `de -wet` in titles listed more than 1,000
titles with nothing marked, while `de` alone found none and the page said "No title or stored paragraph holds de".
(3) The explanation on the page said common words are not searched in paragraphs without a determined language; it
is the other way round (`het` found 362 passages there and "nothing" in Dutch paragraphs).
For these three the database is now asked, before the search, what each text search configuration would drop: of
every term whether anything is left of it, and of every word in it as the index reads words (`van_wet` is "van" and
"wet", `l'article` is "l" and "article"). A query that excludes such a word, alone or inside a phrase, where it
cannot be told is refused with the reason (`pensioen -het` in Dutch paragraphs: status 400, "-het cannot be applied:
het is too common to be looked for in Dutch paragraphs"); a query that holds nothing else in every place searched is
refused (`de` and `de -wet` in titles, `het` in Dutch paragraphs); otherwise the search runs and the page says which
places were not searched and which words were left out where (`het` everywhere: 963 passages, "Not searched for this
query: titles and Dutch paragraphs"; `de pensioenen van zelfstandigen`: 195 passages, "left out of the search there:
de (titles, Dutch paragraphs, French paragraphs); van (titles, Dutch paragraphs)"), and "nothing found" no longer
claims that no paragraph holds the words when a place was not searched. The explanation is corrected.
(4) `a_b` was searched as the letters a and b on PostgreSQL (578 passages) although `a` is refused; the length rule
now counts letters and digits that stand together, on both databases (status 400 for `a_b` and `a:b:c`).
(5) Titles came first without a bound: `wetsvoorstel` (799 titles) filled the first 40 pages with titles on
PostgreSQL, and on SQLite `wet` and `voorstel` (more than 1,000 titles each) listed no paragraph at all. At most ten
titles are now listed before the paragraphs, with the number of titles that match and a link to all of them
(`wetsvoorstel`: ten titles of 799, then paragraphs from the first page on; `wijziging`: ten of 829); "titles only"
lists every title.
(6) The statement of what is searched named 4 other documents as searched and then said such documents are not; it
now excepts them ("except the 4 named above" on the local copy).
(7) With the filter on the type of the main document PostgreSQL left the index: for "WETSONTWERP - KAMER" (832
document texts) the plan walked 914,649 paragraphs and tested each (1.9 s in the database), and the query for the
paragraphs, three times each, took 2.4 to 5.3 s for `artikel`, 1.8 to 2.0 s for `de`, 1.6 to 2.3 s for `pensioen OR
pension`, 1.9 to 3.5 s for `wet` and 1.5 to 1.7 s for `loi`. The filter is now turned into the list of document texts
it leaves before the index is read: the same queries took 0.21 to 0.24, 0.04 to 0.07, 0.05 to 0.10, 0.10 to 0.17 and
0.13 to 0.17 s, and the plan reads the GIN index (0.27 s in the database for `artikel`). Whole pages through the test
client, three times each: with that filter `artikel` 0.26 to 0.29 s, `wet` 0.18 to 0.23 s, `loi` 0.25 to 0.28 s,
`pensioen OR pension` 0.13 to 0.17 s, `dierenwelzijn` 0.09 to 0.15 s; with the status HANGEND KAMER `artikel` 0.32
to 0.41 s. Without a filter the five queries of the entry above took 0.07 to 0.15 s, `wet` 0.22 s and `artikel` 0.21
to 0.24 s. The first searches after the server was started took 2 to 6 s (nothing in its memory yet, default
settings, other work running on the laptop).
(8) The announcement of `import_texts --scope main` counted an address as "in the archive" whenever any answer was
kept for it; an answer that was not a PDF is kept as evidence and asked for again, so after such a run the next one
announced too few requests. An address now counts as in the archive only when the last answer kept for it starts as
a PDF does. On the local copy all 1,270 PDF snapshots do, so the plan is unchanged: 1,543 requests, 185 minutes.
(9) The number of main documents gone through was set only when a run reached its end, so a run ended by a stop rule
or by the user printed 0; it is now counted as the run goes.
Found while fixing, same kinds of fault, fixed too: a query with "titles only" and a language other than Dutch left
nothing to search and was answered "No title or stored paragraph holds ..."; it is now refused with the reason. With
`--refetch-unreadable` an archived PDF that cannot be read is asked for again, which the announcement did not count;
it now says so and counts every archived document as a possible request (on the local copy 5: at most 1,548 requests,
186 minutes). The label of the simple search now says that each search reads every stored paragraph.
Tests: `manage.py test tests` passes with 524 tests on SQLite (28 skipped: 26 need PostgreSQL and say so, 2 from
earlier items) and with 524 on the local PostgreSQL (7 skipped: 5 are for the simple SQLite search, 2 from earlier
items); `makemigrations --check --dry-run` reports no changes on both; `openspec validate --all` passes (23). Run
against the code as it was before the fixes, 16 search tests and 3 tests of the text step failed on PostgreSQL, and 6
and 3 on SQLite. Thirteen of the fixed rules were then broken on purpose one at a time and the tests failed every time.
Search on SQLite again, three times each, while other work was running on the laptop: `flexi-job` 0.9 to 1.1 s after
a first run of 40 s (the 935 MB file was not in memory), `dierenwelzijn` 1.0 to 1.3 s, `"koninklijk besluit"` 0.2 s,
`pension OR pensioen` 0.3 to 0.4 s, `tijdelijke werkloosheid overmacht` 0.8 to 1.1 s, `wet` 0.04 s and `voorstel`
0.3 s (ten titles, then paragraphs); with the type filter `artikel` 0.8 to 1.1 s (2.8 s the first time), `pensioen OR
pension` 0.8 s, `dierenwelzijn` 0.7 s. So the simple search answers in about a second once the file is in memory and
far slower before that; it was not restricted further, and its label says so.
Not checked: the production PostgreSQL, the containers and the automatic checks on GitHub (nothing was pushed); a
browser; whether readers understand the notes about common words. Known and left: a wanted phrase that begins or ends
with a common word finds every passage with the other words of the phrase in their places (the page names the words
left out); an excluded term such as `-l'article` is refused in French paragraphs where `-article` is not.

2026-12-25, work item 23 brought up to date with work item 22 (the scheduled refresh, merged into `main` first): the
two branches were merged and nothing was fetched. The step that obtains, reads and stores one document is one
function for both, `read_document` in `legislation/bulktexts.py`: the refresh calls it as before, and `import_texts
--scope main` counts a document that would need a request past its limit as waiting, from the same answer
("no-budget") the refresh gets. A text the refresh stores goes through `store_text` like every other text, so on
PostgreSQL it is indexed for the search in the transaction that stores it; two tests were added for that path (one
checks that the index is asked for each text a refresh stores, one, on PostgreSQL, finds such a text through
`/search/` without `build_search_index`). The header now links Dossiers, Members, Search, Topics and Recent changes,
and its links wrap onto a second line on a narrow screen instead of running off it.
Tests: `manage.py test tests` passes with 591 tests on SQLite (29 skipped: 27 need PostgreSQL and say so, 2 from
earlier items) and with 591 on a PostgreSQL 16.2 started on the same laptop for this check (7 skipped: 5 are for the
simple SQLite search, 2 from earlier items). That PostgreSQL is the embedded build of the Python package `pgserver`
as it lay in the local package cache; it holds no time zone data and refuses `SET TIME ZONE 'UTC'`, so the suite ran
there with scratch settings that skip that one statement (the server runs in GMT). `makemigrations --check --dry-run`
reports no changes on both: the two items' migrations are in different applications (`legislation.0007`,
`sources.0005` and `0006`) and need no merge migration. `migrate` applied `sources.0005` and `0006` to the copy of
the local database (`var/wt/dev.sqlite3`), which already held `legislation.0007`. `openspec validate --all` passes
(24). `manage.py refresh 56 --help` prints its options.
Opened with Django's test client on that copy: `/changes/` (200, no change recorded), `/changes/latest/` (200, "No
refresh run has finished yet": this copy has no run), `/search/?q=dierenwelzijn` (200, 56 passages, 1.1 s),
`/topics/` (200), `/overview/56/` (200, 350 comparisons), the start page with its search form, and the overview of
56K1971 (200, main descriptor ENERGIEBELEID linked to its topic page). With one change of status and a later
comparison written for that dossier inside a transaction that was rolled back, the same overview showed the topic
link, the "Recent changes" block with both status values and the line "found unchanged", and `/changes/?dossier=56K1971`
listed the change; afterwards the copy held no change event, no run and no comparison time.
Not checked: a browser (the header was not looked at on a narrow screen, only its style rule was changed); a refresh
against the site or on real pages after the merge; the production PostgreSQL, the containers and the automatic checks
on GitHub (nothing was pushed). Known and left: the refresh reads the texts of a dossier that lists an adopted text;
the main document of a new pending bill it finds is read by the next `import_texts --scope main`, so until then such
a bill is found by its title only.

2026-12-25, work item 24 (amendment sheets of bulk dossiers, `manage.py import_amendments`): 552 tests run on SQLite
in memory (550 pass, 2 skipped); 49 are new: 22 in `tests/test_amendment_reader.py`, 14 in
`tests/test_bulkamendments.py`, 11 in `tests/test_amendment_pages.py`, 2 in `tests/test_refresh.py`. The tests ask
nothing of the site: every sheet in them is built by the builders in `tests/`.
The trial that came first: 20 amendment sheets of legislature 56 were fetched from the Chamber's site through the
application's fetcher (20 requests, five seconds apart, 141 seconds; 349 pages, 3.9 MB), chosen to be varied and not
drawn at random: sheets of one amendment by members, sheets of the government, the two largest sheets of the
programme law (56K0909002 with 24 amendments and 56K0909029 with 69), a budget sheet and sheets with sub-amendments
(two sub-amendments in all; corrected after review: no trial sheet prints a withdrawal marker, so a withdrawn
amendment is covered only by built sheets in the tests and by amendment 1 of the case file 55K3719004). The reader as it stood (amendments-0.1, written against two sheets of legislature 55)
found 220 amendments on them and reported 97 problems on 14 of the 20 sheets (42 "no amending text", 31 "no target
line", 17 about a heading, 7 about a marker), and for 40 amendments its Dutch target line differs from the one the new
reader stores. The causes seen in the sheets: it trusted the language guessed per block, which is unreliable for a
short block such as "Art. 3"; it did not know the lines printed in brackets under a heading; and it did not know the
headings of the government. The reader was rewritten from these sheets (amendments-0.2).
**Refusal rate of the new reader on the trial: 16 sheets read in full, 4 read in part, none refused; 216 of 220
amendments read, 4 not read (1.8%).** The four, each stored as not read with its reason and none of its text:
56K0963003 no. 6 (a block in four columns, "a table"; corrected after review: that block is the signature block of
an opinion of the Council of State printed after the amendment, see the entry below), 56K1378019 no. 12 (the legend of a chart runs
across both language columns), 56K0909002 no. 15 and 56K1378041 no. 159 (a quotation mark closes wording that was
never opened, a misprint in both). A first form of the quotation rule, applied per line, had refused 44 of the 220,
nearly all wrongly; it now counts the marks over a whole instruction. For the three amendments of the two case files
of legislature 55 the new reader gives the same sponsors, withdrawal markers and proposed text as before; the line in
brackets under a heading is now a part of its own, and the signature block of 55K3469002 is stored in full. The readings were checked against the stored text blocks of the
sheets while the reader was written; nobody has read them against the printed pages, and the 20 sheets are what the
reader was built on, so the rate on the other sheets is not known and may be worse.
On the local database copy (migration `legislation.0008_amendment_origin_and_sheet_reading` applied; it was numbered
0007 until work item 23, which has a `legislation.0007` of its own, was merged in): the 20 trial sheets were read again from their
stored text without a request (220 amendments of 18 dossiers stored with origin "software", 20 sheet readings; the 3
amendments of case files keep origin "editor"). `import_amendments 56 --dry-run` prints: 807 sheets listed, 20 up to
date, 784 to ask of the site (about 91 minutes at one request per five seconds), 2 without a file on the dossier
page, 1 listed as larger than the fetch limit (56K0854045). **The full fetch has not been run.** `coverage 56` and
`/overview/56/` give: 807 sheets listed, 20 read, 216 amendments read, 4 not read, and 10 dossiers that have both a
comparison and a read amendment. Of the 350 dossiers with a comparison, 211 list at least one amendment sheet (540
sheets), so that last figure can at most reach 211 once every sheet is read.
Pages opened through the application on that copy: the amendments page of each of the 18 dossiers answers with one
card per read amendment, each marked "read by software, not checked by an editor", the notice at the top and the
list of what was not read (56K909: 92 cards and a list with the one amendment not read and the 11 of its 13 sheets
that are not imported yet); the two case-file dossiers show no notice. The comparison of 56K909 (text as introduced against the
text adopted in plenary, Dutch) shows 58 amendment lines under 23 paragraphs, that of 56K963 25 lines under 21
paragraphs, that of 56K1378 2 lines. On 56K963 the lines name government amendments 2 and 4 under the paragraphs
those amendments insert; on 56K909 most lines are for the commencement clause ("de dag van de bekendmaking van deze
wet in het Belgisch Staatsblad"), which several amendments propose in the same words: the page says a stock phrase
can match several amendments. Speed, in processor seconds on the authoring machine, best of five: the comparison
of 56K909 (1,196 paragraph rows, 436 changed or added with words, 92 amendments read with 349 proposed paragraphs)
takes 1.64 without amendment lines and 2.09 with them; applying the matching rule to every change as the change
inspector applied it to one took 31.3 for the same 23 paragraphs, so the proposed wording is now prepared once per
page (same rule, same result). 56K963: 0.97 and 1.00. `/downloads/amendments.csv` gave 223 rows (220 "software", 3
"editor"; 4 not read) and `/api/v1/dossiers/56K909/amendments/` 93 entries.
The scheduled refresh now also reads the amendment sheets of a dossier it wrote; that is covered by tests only: no
refresh run was made. Not done: a change event of its own for "amendment read" (the stored text of a sheet is
recorded as "text stored"); the outcome of an amendment; identifying signatories (the page prints headings and
signature lines as printed and adds no group; that sentence was not true of the first version, which printed the
group of the dossier page beside a matched name: see the entry below).

2026-12-25, amendment sheets, after an independent review (work item 24): 656 tests run on SQLite in memory (627
pass, 29 skipped: they need PostgreSQL or a saved page that is not in the repository); 16 are new since the entry above (9 in
`tests/test_amendment_reader.py`, 6 in `tests/test_bulkamendments.py`, 1 in `tests/test_amendment_pages.py`), each
seen to fail on the code as it was. `makemigrations --check --dry-run` reports no changes; `openspec validate
--specs` passes for 25 specifications. No request was made to any site for this entry: the 20 stored trial sheets
were read again from their stored text. What the review found and what was done:
- **A political group reached the page through software.** A sponsor named in a heading was joined to the author
  line of the dossier page, and the amendments page and the JSON then gave that line's group beside the name (340 of
  the 352 sponsor rows of the trial were joined). For an amendment read by software no name is joined to anything
  now: the page shows the heading as printed and the signature lines as printed, the JSON gives `listed_author` as
  `null`. After the re-read: 352 sponsor rows, none joined; the 18 amendments pages show 216 cards, none with a
  "Tabled by" line, and no group outside a signature line the sheet prints. Case files keep the link, which an
  editor follows up.
- **Signature lines were stored as justification.** A minister's title and the name under it, printed as two
  paragraphs or under the last sentence of a paragraph, and a name line with a stray mark after its bracket, ended
  up in the justification of seven trial amendments (56K1093002 no. 1, 56K0913008 nos. 33 and 34, 56K0963003 nos. 4
  and 5, 56K0914005 no. 4, 56K0034003 no. 9). They are signature lines now. Checking this turned up a fault the
  review had not listed: on 56K0909002 the two names that sign no. 21, a short amendment printed as one paragraph,
  were stored as signers of no. 20 before it (and likewise two names on no. 14). Names that close a paragraph now
  sign the amendment that paragraph ends in. After the re-read every one of the 216 read amendments has a signature
  line; for the 205 tabled by members every name of the heading is among the signers and none has more signers than
  its heading names (two headings spell a name differently from the signature, "Vanbesien" and "Van Besien", as the
  sheet does), and the 11 of the government are signed by a minister's title and name.
- **Text printed after a justification was attached to the amendment.** The justification runs to the next heading,
  so an annex, or an amendment under a heading the reader does not know, was stored as justification of the
  amendment before it. An amendment is now stored as not read when a heading in capitals, a second justification
  heading, a target marked as new, or an article line followed by quoted wording stands after its justification
  began. This is not only a built case: 56K0963003 no. 6 is followed by an opinion of the Council of State ("ADVIES
  VAN DE RAAD VAN STATE"), and its reason now names that line; the "table" reported before is the opinion's
  signature block. An article line alone does not have that effect, because the justification of the same amendment
  comments article by article. Lines that read like an amendment before the first known heading of a sheet, a sheet
  that does not start at the number after the last amendment of the sheet before it, and a first sheet that does not
  start at 1 give a note on the sheet, which then counts as read in part. None of the 20 trial sheets gets such a
  note: the 9 that are the first of their dossier start at 1, and for the other 11 the sheet before is not stored.
- **A line that read as a heading already on the sheet cut an amendment silently.** Both amendments are now stored
  as not read.
- **`--limit` could stop on the same sheets every run.** It counted sheets that can never be read. It now counts the
  sheets for which the site was asked or a stored text was read; the command prints "sheets asked for or read". A
  refusal by the database while stored sheets are read again is now a problem of that sheet and no longer ends the
  run.
- **Two migrations numbered 0007.** `main` (work item 23) was merged into this branch and this item's migration is
  now `legislation.0008_amendment_origin_and_sheet_reading`, after `0007_search_index`. A database that had applied
  it under its old number (only the local copy of this work) needs `migrate legislation 0008 --fake` once, and
  keeps a record of the old name in `django_migrations` that nothing reads (removed from that copy, see the entry
  below); any other database takes it with a plain `migrate`.
- **The overview contradicted itself**, saying under its table that the amendments "have not been read here" while
  counting 216 read above it. The note now says what the column counts, and the figures add how many read
  amendments were read by software and not checked by an editor (216 of 216).
- **This file overstated the trial**: no trial sheet prints a withdrawal marker (corrected in the entry above).
- **Speed of the comparison page.** The step that matches changed paragraphs against proposed wording took 0.72
  seconds for 56K909 (436 changed paragraphs against 349 proposed paragraphs; two runs, 0.72 and 0.73) and takes
  between 0.07 and 0.15 over four runs now, with the same 58 lines under the same 23 paragraphs (25 under 21 for
  56K963, 2 for 56K1378): pairs that cannot be alike are set aside by length, by letter counts and by shared runs
  of four letters before the full comparison, and a test compares the result with the plain comparison on 270 built
  cases, the hardest ones for each shortcut among them. The whole page of 56K909 answered in 1.58 seconds (best of
  five, through the application, on the authoring machine).
The trial after these changes (reader amendments-0.3): 16 sheets read in full, 4 in part, none refused; 216 of 220
amendments read and the same four not read. `import_amendments 56 --dry-run`: 807 sheets listed, 20 up to date, 784
to ask of the site (about 91 minutes), 2 without a file, 1 over the size limit. `coverage 56` and `/overview/56/`:
807 listed, 20 read, 216 amendments read (216 by software), 4 not read, 10 dossiers with a comparison and a read
amendment. `/downloads/amendments.csv`: 223 rows (220 software, 3 editor; 4 not read).
Still true: the reader was built on these 20 sheets and nobody has read its output against the printed pages. What
it would still get wrong: an annex that opens without a heading in capitals, a marked target or quoted wording is
taken into the justification before it; a signature in a form the reader does not know, other than a line shaped
like a name, stays in the justification; the note on where a sheet starts rests on numbering that runs on from sheet
to sheet, seen on first sheets only (11 of 11 start at 1, the two case files included), and has not fired on any
real sheet. **The full fetch of the other 784 sheets has not been run.**

2026-12-25, amendment sheets brought in step with the search of work item 23 (work item 24): `main` with work item
23 was already merged into this branch (see the entry above); this entry settles what the two items mean for each
other. The text of an amendment sheet is stored by the same step as every other text, so the search of work item 23
found its paragraphs from the start, while the statement at the top of the search page still said that amendments
are not searched and counted the stored sheets as "other documents of dossiers an editor prepared". Decision:
**stored amendment sheets are searched, and the page says so.** A passage from a sheet shows the type the dossier
page prints for the document, the label "amendment sheet: proposed wording and its justification, not the text of
the bill" and a link to the amendments page of the dossier; the statement counts the sheets whose text is stored
against the sheets the dossier pages list, and names the rest among what is not searched. On PostgreSQL a sheet is
indexed in the transaction that stores it, like any text. 659 tests run on SQLite in memory (630 pass, 29 skipped:
they need PostgreSQL or a saved page that is not in the repository) and 659 on the embedded PostgreSQL 16.2 of the
Python package `pgserver` (652 pass, 7 skipped: 5 are for the simple SQLite search, 2 from earlier items), run with
a scratch data folder and the same settings shim for the time zone as for work item 23. 3 tests are new: 2 in
`tests/test_search.py`, 1 in `tests/test_bulkamendments.py` (sheets stored by `import_amendments` are found by a
word of their justification without `build_search_index`, and the link opens the text page of the sheet at that
paragraph). `makemigrations --check --dry-run` reports no changes; `openspec validate --all` passes for 25
specifications. No request was made to any site.
On the local database copy (SQLite, so the simple search): the record of the old migration name was removed from
`django_migrations` and `showmigrations legislation` shows 0001 to 0008 applied. The search page states: 1,963
dossiers, text stored for 386 of them (1,270 documents), "22 of the 809 amendment sheets the dossier pages list"
(the 20 trial sheets and the 2 of the case files; 807 of the 809 are of legislature 56), "2 other documents of
dossiers an editor prepared", and among what is not searched "the other 787 amendment sheets". `amendement` gives
more than 1,000 passages, 16 of the first 20 from sheets, each labelled; `rechtvaardige fiscaliteit noodzakelijk`
(three words of the justification of amendment 4 on 56K0909002) gives one passage, that paragraph, and its link opens
`/d/56K909/doc/002/#p6-13` with that anchor on the page. Also opened through the application: the amendments page of
56K909 (92 amendments marked as read by software), the comparisons of 56K963 (25 amendment lines under 21 paragraphs)
and 56K909 (58 under 23), `/overview/56/`, `/downloads/` and `/downloads/amendments.csv` (223 rows: 220 software, 3
editor), `/changes/`, `/topics/`; the header links Dossiers, Members, Search, Topics and Recent changes. `coverage 56`
and `import_amendments 56 --dry-run` print the same figures as in the entry above.
Not checked: the search of sheets on a PostgreSQL copy holding the real texts (on PostgreSQL only the tests ran;
the ranking of sheet passages among bill passages was not looked at); the search page in a browser. The search has
no filter that leaves amendment sheets out or shows only them, and it searches the sheet's stored paragraphs, not the
amendment records: a passage does not say which amendment it belongs to, and the text of an amendment stored as not
read is found as well, since it is printed on the sheet.

2026-12-25, work item 27 (follow a dossier: Atom feeds; licence of the data), on branch `feature/feeds`, no request to
any site: 628 tests run on SQLite in memory and pass (29 skipped: they need PostgreSQL), 37 of them new (35 in
`tests/test_feeds.py`, which parse every feed with the standard library XML parser, and 2 for the licence setting);
`openspec validate add-feeds` passed before archiving and `openspec validate --all` after it (25);
`makemigrations --check --dry-run` finds no change (the item adds
no table). On the copy of the local database (`var/wt/dev.sqlite3`: 1,963 dossiers, 738 of which print a main
descriptor, no change event and no refresh run), through Django's test client with `SITE_URL=http://localhost:8000`:
as the copy stands, `/changes/feed/` is a valid feed without entries (1,361 bytes) whose subtitle says that no change
has been recorded yet. Then, inside one transaction that was rolled back, a run and 219 change events were written
from real stored values (60 "new dossier", 60 "document listed", 56 "status changed", 23 "calendar line added", 10
"text stored", 10 "version found"): the site feed held the newest 100 entries (145,772 bytes, every entry with id,
title, updated, published and summary, ids unique and the same in a second answer); making it took 33 to 38 ms (median
of 20 answers, three runs of the script) with one database query; the same request with `If-None-Match` was answered
304 with no body in 5 to 8 ms, also one query, and with `If-Modified-Since` 304; `?kind=status-changed` gave 56
entries; the feed of 56K251 gave its 4 entries (7,346 bytes), the feed of 56K1, which had none, a valid empty feed
that says so; the feed of the topic ECONOMISCH BELEID gave 66 entries of 16 dossiers, all of which print that
descriptor, and its subtitle says "738 of the 1963 stored dossiers (38%)"; an unknown dossier and an unknown
descriptor were answered 404 and an unknown kind 400; `/changes/`, the overview of 56K251 and the topic page each
carried the link in the page head and the "Follow" link. After the rollback the copy again held no event and no run.
The events of that trial were made by a script, not by a refresh: the status changes read "from no status printed",
which no real run would have recorded for these dossiers. Over HTTP (`runserver` on that copy, debug mode, no
`SITE_URL`): the feed of 56K251 answered 200 as `application/atom+xml` with `ETag`, `Last-Modified` and
`Cache-Control: public, max-age=3600`, the same request with its `ETag` 304 and 0 bytes, HEAD 200, POST refused
(403 by the cross-site check; 405 in the tests, which do not run that check).
Not checked: a feed reader or a feed validator service (the documents were parsed, not submitted anywhere); a
browser (whether it offers the feed from the page head); PostgreSQL, the containers and the checks on GitHub (nothing
was pushed); a feed of changes recorded by a real refresh; the times on a server. The statement that official acts
carry no copyright was read in the 1994 Copyright Act in translation; its present article in the Code of Economic Law
was found in a secondary source only (`LICENSE-DATA.md` says so). The citations of work item 20 still build their
address from the request and not from `SITE_URL`.

2026-12-25, work item 27, fixes after review, on branch `feature/feeds`, no request to any site: 634 tests run on
SQLite in memory and pass (29 skipped: they need PostgreSQL), 6 of them new and 3 changed, all in
`tests/test_feeds.py`, each seen failing before its fix; `openspec validate --all` passes (25);
`makemigrations --check --dry-run` finds no change. What changed: (1) a character that XML 1.0 does not allow in
a stored value (a control character, U+FFFE, U+FFFF) made every feed that words the value answer 500, or 200 with
a document no parser reads; the feed writer now gives U+FFFD in its place and the stored value stays as it is.
Checked on the way: the HTML parser that reads the Chamber's pages (lxml 6.2.1, libxml2 2.11.9) drops every such
character, typed or as a numeric reference, so no page read today can store one; the fix guards the feeds against
a value that arrives another way. (2) `Last-Modified` counts whole seconds, so a reader that sends only
`If-Modified-Since` was told "not modified" for a change recorded in the same second as the newest one it held;
the header is now sent only when the time of the feed is at least a minute old, and an answer before that has the
`ETag` alone. (3) A feed without entries before any refresh run carried the time of the answer, so two answers
differed; it now carries the time of the newest stored copy. (4) The overview of a dossier an editor prepared
(55K3469, 55K3719) offered a feed that can bring nothing; it now shows no "Follow" link and says why, as does
`/changes/?dossier=<code>`, and the feed of such a dossier says so also when it holds changes recorded earlier.
(5) The page of a descriptor that ends in `/feed` was refused with 400 when asked with `?page=`; it is answered.
On the copy of the local database (`var/wt/dev.sqlite3`, 1,963 dossiers, no change event, no refresh run),
through Django's test client with `SITE_URL=http://localhost:8000`: as the copy stands, `/changes/feed/` (1,361
bytes, no entry) carries `updated` 2026-12-25T13:19:36.073755+00:00, which is the newest stored copy, is the same
document in a second answer, and is answered 304 to `If-Modified-Since` and to `If-None-Match` (3 queries). Then,
inside one transaction that was rolled back, with the same 219 scripted events as above: the site feed again held
100 entries in 145,772 bytes with one query; its median time over 20 answers was 48 to 60 ms in four runs and its
304 took 10 to 28 ms, on a machine doing other work (33 to 38 ms and 5 to 8 ms earlier that day); taken in turn in
one process, 40 answers each, twice, the answer took 38 and 39 ms with the replacement of characters and 36 and 37
ms without. With U+001B put into the stored title of 56K1054 and U+000B and U+FFFE into the value of one event,
the site feed, `?kind=other` and the feed of that dossier answered 200 and were well formed, with U+FFFD in the
title of the entry and in the subtitle; the stored title still held U+001B. With two events 0.1 and 0.9 seconds
into the same second, the answer after the first carried no `Last-Modified`, and a request with only
`If-Modified-Since` of that second was answered 200 with the second event. The overviews of 55K3469 and 55K3719
show no "Follow" link and no link in the page head and say why, and their `/changes/?dossier=` pages show no
"Follow" link and say why; their feeds are valid, empty and say so; the overview of 56K251 keeps its link. A 304 of a dossier feed makes 6 queries (4 to
11 ms), of a topic feed 4. After the rollback the copy again held no event and no run. Over HTTP (`runserver` on
that copy, port 8793, debug mode, then stopped): `/changes/feed/` answered 200 with `Last-Modified: Fri, 25 Dec
2026 13:19:36 GMT`, an `ETag` and `Cache-Control: public, max-age=3600`; 304 with 0 bytes to `If-Modified-Since`
alone and to `If-None-Match`; two answers were the same 1,361 bytes; `/d/55K3719/` showed no "Follow" link and the
sentence that says why.
Not checked, as before: a feed reader, a feed validator, a browser, PostgreSQL, the containers, the checks on
GitHub, a change recorded by a real refresh. Known and left: a reader that sends only `If-Modified-Since` does not
learn of a corrected dossier title until the feed's next change (the `ETag` covers it); should dossiers ever print
both a descriptor `X` and a descriptor `X/feed`, the page of the second cannot be reached (no stored descriptor
holds a slash).

2026-12-25, work item 29 (each extraction step done a second and third way by program), figures renewed on
2026-12-26 after three reviews: 754 tests pass on SQLite in memory (29 skipped as before), 52 of them new, on
documents built in the tests: a government bill whose chapter heading is printed three times with the bill last (the
layout of 56K1550), an adopted text, an amendment sheet, and fixtures on which the methods must disagree or cannot
answer (a bookmark on the page of the preliminary draft; articles that go on after an annex heading; a last article
that reads otherwise in the adopted text; stored text reversed; a file with a page the second reader cannot load;
only a bookmark beside the first way; a dossier page that prints no law). `manage.py cross_check 56` on a copy of
the local database, without any request to the Chamber, computed the whole legislature again on 2026-12-26 in 10
minutes 11 seconds (14 minutes 6 seconds on 2026-12-25); a run with nothing to do takes 5 seconds
and writes nothing. What it stored:

| Check | Compared | All methods agree | Within the stated tolerance | Disagree | Not comparable |
|---|---|---|---|---|---|
| Where a version starts and ends (first way; run of numbered articles; wording shared with another document; bookmarks of the PDF, which give pages only) | 1,240 documents | 207 | 311 | 250 | 472 |
| Text of the PDF (stored text from pdfplumber; PDFium) | 1,260 documents, 40,343 pages | 937 | 219 | 104 | 0 |
| Number and date of a document (dossier page; first page of the PDF; file properties) | 1,260 documents | 1,246 | none | 14 | 0 |
| Counts of changed paragraphs (pairing in reading order; pairing without order) | 574 dossier-languages | 371 | 166 | 37 | 0 |
| Amendments on a sheet (reader; Dutch headings; French headings in a second reading) | 20 sheets | 20 | none | 0 | 0 |

One source, no second method, and therefore counted apart and never as agreement:

| Check | Dossier pages | No rule is broken | A rule is broken | No rule could be tested |
|---|---|---|---|---|
| The dossier page against five rules | 1,961 | 1,914 | 47 | 0 |

What the reviews changed in the rules that make a verdict (the methods themselves are as on 2026-12-25, and every
answer they give is the same):

- A bookmark of the PDF gives pages, never a paragraph. It is no longer counted among the methods that "give the
  same first and last paragraph", and where it is the only answer beside the first way the row is "within tolerance"
  with words of its own ("on the pages the PDF's bookmark gives; no paragraph compared"), never agreement: 4
  documents (document 001 of 56K1130, 56K1702, 56K1703 and 56K1869), which were counted as agreeing before.
- The tolerance of 6 blocks now holds for the first paragraph only. A last paragraph that differs at all is a
  disagreement: nothing printed explains a difference there, and 4 blocks is a whole article in two languages. This
  moved 89 documents from "within tolerance" to "disagree".
- The rules a dossier page must satisfy have verdicts of their own and a table of their own, and a rule the page
  prints no values for is "not tested" where it used to count as holding.
- A file with a page the second reader cannot load is stored as not comparable with the page named and no longer
  stops the run; an error nobody foresaw in one document is listed, nothing is stored for that document, the other
  documents and checks are computed and the command ends with an error. A file the second reader cannot open is no
  longer reported as a file whose properties hold no number. A check named twice runs once. A document of the
  Senate is kept under its full code, since one dossier page can list several Senate documents numbered 001.
  In the stored copies of legislature 56 no file has such a page, none failed to open and no document failed, and
  no text of a Senate document is stored yet.

How to read these figures, and what they do not show:

- They are rates of agreement between programs, not rates of correctness. Nobody read the 207 documents on which
  all methods agree (three methods that give paragraphs in 149, two in 58; in 73 of the 207 a bookmark also gives
  the pages). Three of the four start-and-end methods read the same stored blocks, so a block the PDF reader cut
  wrongly misleads all three; only the bookmarks are independent of the blocks, they give pages and not paragraphs,
  and only government bills have them (214 of the 768 documents with a comparison).
- Start and end, "within tolerance" (311): in 307 the last paragraphs are the same and the first paragraphs lie 1
  to 6 blocks apart. 215 differ by 4 blocks: in 210 of them the run of articles starts 4 blocks later, at article
  1, where the first way starts at the heading of a first chapter or title with its title in two languages; in 5
  it is the shared wording alone. 82 differ by 2 blocks, all from the shared wording: in 74 it starts 2 blocks
  earlier (63 adopted texts, 11 proposals for a resolution), and in the 6 of these that were opened, all adopted
  texts of resolutions, those 2 blocks are the opening words "De Kamer van volksvertegenwoordigers," in two
  languages, which the first way leaves out; in 8 it starts 2 blocks later, and none of those was opened. 10 differ by 1, 3, 5 or 6 blocks. The remaining 4 are the documents with
  only a bookmark beside the first way.
- Start and end, "not comparable" (472): 371 documents only say that their text is that of another document; for
  97 no version is stored (in 53 the finder finds none, in 42 it reads that the text is that of another document
  and no version is stored, in 2 it locates a text that was refused when the versions were stored), and in 47 of
  these 97 another method does give a first and last paragraph (not followed up here); in 4 only the first way
  answered (document 001 of 56K0206, 56K0326, 56K0584 and 56K0920).
- Start and end, the 250 disagreements: 161 differ by more than 6 blocks or do not lie on the bookmark's pages; 89
  differ only in the last paragraph, by 1 to 6 blocks (in 84 the shared wording ends elsewhere, in 5 the run of
  articles does). The one method without which the others agree within the tolerance is the shared wording in 186,
  the first way in 11 (adopted texts and articles adopted at a first vote), the run of articles in 4; in 49 no one
  method is singled out. The 15 largest were opened in the stored text. In 11 the first way, the run of articles
  and (where there is one) the bookmark give the same place and the shared wording is wrong: it runs on through
  annexes and tables both documents print (56K0288, 56K0713, 56K0216, 56K1038, 56K1736, 56K0651, 56K1378 document
  037), or finds only a part or the preliminary draft (56K0909, 56K0963, 56K1778, 56K1030). In 2 adopted texts
  (56K0963 document 030, 56K1378 document 028) the first way stops at the heading of an annex and both other
  methods run on to the end of the document: the first way does what the site says it does (annexes are left
  out), and the run of articles cannot see an annex in an adopted text. In 56K0619 the first way and the bookmark
  give the bill on page 27 and both other methods are wrong (the annexed cooperation agreement; the preliminary
  draft). One is open: 56K1538 document 001 prints two bills (pages 61 to 68 and 225 to 232) and the methods take
  different ones. None of the other 14 showed the first way placing a text in the wrong part of a document. The
  other 235 disagreements were not opened.
- The two dossiers a reader reported: in 56K1550, where a reader found the first way starting in the wrong part
  before the finder was hardened, every method now starts document 001 on page 96, where the bookmark puts the
  bill (pages 96 to 123), and the first way and the run of articles end at the same paragraph; the row is a
  disagreement because the shared wording ends 2 blocks earlier, in the last article, whose stored Dutch paragraph
  carries the dating line and the signatures (see the faults below). Document 004 is within tolerance and document
  007 is a disagreement of the same kind (shared wording 2 blocks earlier). In 56K1754 document 001 three methods
  give the same first and last paragraph and the bookmark gives their pages (96 to 115); document 003 is within
  tolerance (4 blocks at the start) and document 007 is a disagreement (the shared wording ends 6 blocks earlier).
- What the second reading of the PDFs found in the stored text (first ways are not changed in this work item; each
  is a proposed follow-up): 20 documents hold font codes "(cid:…)" in place of letters on 1,015 pages (44,167
  lines; the font gives no characters, so neither reader can read them); 35 documents hold 138,276 lines read
  backwards, from rotated pages; table text is stored twice on some pages (56K1508 document 001); two language
  columns are read as one line on some pages; the dating line and the signatures are run into the last paragraph
  of a version (seen in 56K1550, 56K0651 and 56K1538; not counted). The comparison is on letters and digits only,
  never on spaces, and it does not compare the order of the lines and blocks of a page: a page whose lines or
  columns are stored in another order than they are read in still agrees.
- Number and date: the 14 disagreements are all dates, the dossier page against the cover (for example 56K1047
  document 007: page 2028-12-18, cover 2025-12-18; 56K1481 document 007: page 2026-07-02, cover 2027-07-02); which
  is the misprint needs a person.
- The rules: 21 dossiers with a law published before its date, 9 with a document filed before the submission date,
  9 with a gap in the numbering, 8 with a document distributed before it was filed, 3 adopted without an adopted
  text listed; whether the Chamber's page or the parser is at fault is not known for any of them. "No rule is
  broken" says little for most pages: the rule about the law's date could be tested for 261 of the 1,961 dossiers
  and the rule about an adopted text for 362, because the others print no law or no status that says adopted in
  the Chamber (numbering 1,961, filing date 1,958, distribution 1,960). All five rules were tested for 255
  dossiers, four for 112, three for 1,592, two for 1 and one for 1.
- Counts: pairing without order finds more unchanged paragraphs than the pairing in reading order in 63 of 574
  dossier-languages (218 paragraphs in 48 dossiers), partly because the same paragraph stores a line-end hyphen in
  two ways ("inspannin-gen"), which the first way counts as reworded (56K1698 Dutch: 36 paragraphs).
- Legislature 55 (two case-file dossiers, versions declared by an editor): text 9 agree and 1 within tolerance,
  number and date 10 agree, counts 2 agree, no rule broken on either dossier page; the start-and-end check does
  not apply.

The second reader is `pypdfium2` (its package states the licence "BSD-3-Clause, Apache-2.0, dependency licenses";
it wraps PDFium). PyMuPDF was not used because of its AGPL licence, and `pdfminer.six` because it is the engine
under the first reader.

Not done and not checked: the checks do not run in the scheduled refresh, so a text stored after the last run is
shown as "not cross-checked since this version was last stored" until `cross_check` is run again; `docs/DEPLOYMENT.md`
does not mention the command yet; the dossier page has no second reading (its French version is not stored: about
1,961 requests); the tolerances come from this one run on legislature 56, and whether a last paragraph that differs
by a few blocks should be a disagreement or a class of its own is for the owner to say; PostgreSQL, a browser and
the containers were not used; the 20 amendment sheets are those of the trial, the only ones read so far.

2026-12-26, work item 19b (comparison: words broken at a line end, headings printed inside a block; the refresh
reads the main document of a pending bill), on branch `feature/comparison-line-ends`, no request to any site.
Everything below was run on a copy of the local database (`var/wt/dev2.sqlite3`, SQLite, 1,961 dossiers of
legislature 56 and the two prepared dossiers of legislature 55; `var/dev.sqlite3` was not touched). 730 tests run
on SQLite in memory and pass (29 skipped: they need PostgreSQL or a saved page), 28 of them new;
`openspec validate fix-comparison-line-ends` passed before the change was archived and `openspec validate --all`
passes after it (26); `makemigrations --check --dry-run` finds no change.
What changed. (1) The comparison is now `diff-0.3` and the counts `summary-0.3`. A stored paragraph comes to the
comparison with its printed lines. A line end is taken for a break inside a word only when the line ends in a
letter and a hyphen (the plain one, or the soft or non-breaking hyphen some PDFs hold there) and the next line
starts in lower case; such a word is compared as the other version prints it only when that makes the place
equal: one word against the same word, or "netwerk-" / "en" against "netwerk- en". The same in Dutch and French,
and whichever version is named first (see "After review" below); "e-mail", "niet-discriminerende", "vice-eersteminister" and "c'est-à-dire" compare as
before (tests hold each). (2) A stored block is divided before a line that holds only an article number and
before and after a line that holds only the number of a chapter, title, section, subsection or book, unless the
line before ends in a comma or hyphen or the line after starts in lower case. (3) Neither changes a displayed
word: both versions are shown as printed, the page of a document and the search index are as before, and what was
read from the line ends is counted: above the comparison, beside the counts of a dossier, in two coverage figures
and in two keys of the working copy's JSON (`line_ends_set_aside`, `heading_cuts`). (4) The refresh reads the
main document of a dossier that lists no adopted text when that document holds no text, in the same list, under
the same limit of requests and the same failure rules as its other texts, and records "text stored".
Counts before and after. `migrate` had nothing to apply (the copy already held the two new columns of
`legislation/0009`); the 704 stored rows were marked as made by an older version so that the command would write
them again (no row deleted); `build_change_summary 55` wrote 4 rows for 2 dossiers and `build_change_summary 56`
wrote 700 rows for 350 dossiers in 89 seconds, none refused; a second run wrote nothing ("0 row(s) written, 700
already current, 0 not counted"). Legislature 56, `diff-0.2` → `diff-0.3`, both with `stagefinder-0.2`. Dutch:
unchanged 21,330 → 21,888; reworded 9,370 → 9,299 (of which only renumbered 901 → 914); removed 1,222 → 1,197;
added 3,227 → 2,940. French: unchanged 21,682 → 22,217; reworded 9,041 → 8,993 (878 → 895); removed 1,236 → 1,212;
added 3,196 → 2,907. The counts of 98 of the 350 dossiers changed. Legislature 55 (2 dossiers) is the same before
and after: Dutch 26 / 31 (1) / 0 / 9, French 28 / 29 (1) / 0 / 9, nothing read from a line end. The figures
"before" are the stored counts of the entry of 2026-12-25; a recount with the new code and no stored lines gave
the same 704 rows. These totals are still sums of counts that no person has checked.
Words broken at a line end: 69 Dutch words in 7 comparisons and 34 French in 3 are not taken for a change (103;
`coverage 56` prints the same figure): 56K1698 (50 Dutch, 20 French), 56K1750 (11, 12), 56K481 (3, 2), 56K1002
(2 Dutch), 56K1537, 56K1766 and 56K569 (1 Dutch each). 49 paragraphs (36 Dutch, 13 French) that were counted as
reworded are unchanged for that reason; 29 more (17, 12) hold such a word beside another difference, which is
still marked. With this rule alone, no block divided, 35 Dutch and 13 French reworded paragraphs became unchanged
and 18 and 11 more held such a word beside another difference. 101 of the 103 words were listed with their
stored lines and read (the listing could not place 2): soft hyphens (56K1698, 56K481), non-breaking hyphens
(56K1750) and hanging hyphens ("netwerk- en", "transmissie- en"); none was a change of wording. What is left
marked was listed too and is spelling that really differs between the printings ("jointventure" / "joint
venture", "adjunct federale" / "adjunct-federale", "ingeval" / "in geval", "NIS 2" / "NIS2").
Headings: 662 places in 98 Dutch comparisons and 661 in 97 French ones were divided (1,323 in the coverage). The
rows that are not unchanged became fewer in 69 Dutch and 71 French comparisons and more in 7 and 8 (most in
56K743: 17 and 13 more with 47 and 46 places divided, because a heading is now a row of its own that can differ).
56K1754, the case that started this: Dutch 53 unchanged, 124 reworded, 4 removed, 19 added → 57, 126, 4, 15;
French 58, 118, 5, 20 → 62, 120, 5, 16; 8 places divided in each language. What still goes wrong there: article
1 of the bill is stored as one block that holds two paragraphs, which the adopted text stores apart; nothing in
the stored lines tells that from a rewritten paragraph, so it is left. Rows there that hold the same words in the
same order on the other side: 9 → 5 in Dutch, 7 → 3 in French. Most of its reworded paragraphs differ in their
words (115 of 126 in Dutch and 101 of 120 in French under `diff-0.3`; 8 and 16 more differ in punctuation,
spacing or capitals only): the adopted text adds "gewijzigd bij de wet van …" and renumbers.
The ten comparisons with the highest share of changed paragraphs were classified (Dutch, among the 206 of 350
that hold at least 20 paragraphs, under `diff-0.2`): 56K584, 56K206, 56K1435 and 56K1574 (every paragraph), then
56K1338, 56K1113, 56K931, 56K1715, 56K326 and 56K736 (96 to 98%). Both languages together, before → after: added
paragraphs with words the other version does not hold 716 → 713; removed paragraphs that are gone 233 → 233;
reworded paragraphs whose words differ 159 → 159; paragraphs whose every word stands in the same order on the
other side, so the same text divided otherwise, 47 → 32 (added 20 → 7, removed 24 → 24, reworded 3 → 1);
unchanged 14 → 41. These ten are texts that were replaced or rewritten; the comparison is right about them.
What is still shown as changed although the wording is the same, over all 350 comparisons, counted as adjoining
rows that are not unchanged and hold the same words in the same order on both sides (a lower bound: it misses
such text beside a real change): 314 of 13,819 Dutch rows and 257 of 13,473 French under `diff-0.2`; 255 of
13,436 (1.9%, in 83 places) and 183 of 13,112 (1.4%, in 65) under `diff-0.3`. The causes left: several
paragraphs, a list or a quoted text that one printing stores as one block and the other as several, and a
paragraph cut by a page break before a capital letter or a number. The comparison page, the block beside the
counts and the overview say so with these figures.
Both directions: every one of the 704 comparisons was made again with its two versions swapped; the number of
words set aside is the same in all 704, after one correction found by this check (in 56K1766 a hanging hyphen
whose words come back three times in the paragraph was read from the line end in one direction only; the other
reading now holds the space the other printing has, and a test holds the case). The paragraph counts themselves
do not mirror in 60 of the 704 when the versions are swapped; without stored lines, as `diff-0.2` compared, in
61: the alignment takes the first of equally good matches, and this item did not add to that.
Releases: the stored releases hold each paragraph without its line ends, so the comparison under a release is
made without either rule, and its page says so. 43 addresses were digested before and after on the copy: 34 are
the same byte for byte, among them both releases as JSON (37,672 and 134,214 bytes), the index, the paged lists,
both release pages of a dossier and three CSV files. Nine differ: the working copy of five dossiers (the two new
keys, the names of the software, the time of counting, and the counts where they changed) and the four
comparison pages under a release, which differ by the name of the comparison software in the note and in the
links, one added sentence and one empty line, and show the same marks as before (0 and 0; 180 and 189). The
working comparison no longer offers the address under a release when it read anything from a line end, because
the release page would show more marks. An address that carries `engine=diff-0.2` answers 404 with the
explanation (seen for 56K1698), as the existing rule for another version says.
Pages, through Django's test client on the copy: the comparisons of 56K1754, 56K1698, 56K1750, 56K481, 56K743
and 56K1550 in both languages answered 200 in 0.1 to 1.2 seconds and state what was read ("50 words broken at
the end of a line in one version and printed whole in the other are not marked as a difference; in 8 places a
block was divided at a heading printed inside it" on 56K1698 in Dutch; no such statement on 56K1550, where
nothing was read); the Dutch page of 56K1698 went from 46 changed paragraphs to 9 and still shows a word broken
at a line end with its soft hyphens and the space after the line end, as stored (54 soft hyphens in the page);
the overview of 56K1698, `/overview/56/` and `/api/v1/dossiers/56K1698/` carry the figures.
The code was broken on purpose in 12 ways (no break read; a capital after the line end taken for a broken word;
no block divided; the guards of a heading line off; the release offered although a line end was read; the refresh
not reading the main document, or asking again for one that holds a text; and others): tests failed for 10. Of
the two that were not caught, one (a reading kept although it does not make the place equal) got a test and is
caught now; the other removes a first filter whose condition is checked again after the second alignment, so it
changes no result.
The reading by a person: the checklist of 30 comparisons for the owner's hand check was drawn, and its counts
printed, under `diff-0.2`; a reading made with it is a reading of `diff-0.2`. The same draw
(`sample_comparisons 56 --size 30 --seed 2026`) still gives the same 30 dossiers. Five of them have other counts
under `diff-0.3`, all through blocks divided at a heading and none through a word at a line end: 56K1596,
56K1719, 56K1754, 56K1903 and 56K672. In a sixth, 56K481, the counts are the same, but 3 Dutch and 2 French
words broken at a line end, which stand beside other differences, are no longer marked on its comparison page.
Not checked: PostgreSQL and the containers; a browser or a screen reader; the refresh change on real data (a
real run asks the site; five new tests with the existing fakes cover the new text, the limit, a failed request,
an answer that is not a PDF and a main document that already holds a text); German; the digests "before" were
taken on the same copy before the code changed and were not made again. Left out of step on purpose: the dated
entries above keep their figures and their sentence that a word hyphenated at a line end counts as reworded,
which was true when they were written.
After the merge, on the main database, without a request: `migrate`, `build_change_summary 55`,
`build_change_summary 56` (about a minute and a half); until then the pages say that the counts are being made
again. Then `cross_check 56 --check change-counts` (about a minute), see below.

After review (three reviews of this item by program, 2026-12-26; same copy of the database, no request to any
site). 791 tests run on SQLite in memory and pass (29 skipped), 9 of them new in this pass; `makemigrations
--check --dry-run` finds no change and `openspec validate --all` passes (27).
(1) The cross-check of work item 29, merged from `main` into this branch: its second count of changed paragraphs
took the two versions without their stored lines, so it divided no block at a heading, while the stored counts are
now made on divided blocks. Measured on the copy before the correction: for 184 of the 574 counted
dossier-languages the stored counts would not have added up to the paragraphs of that second count, and each
would have been listed as a disagreement that is none. The second count now takes the paragraphs as the first
does (a test holds a block with a heading in it). A stored answer about counts of another comparison version is
never kept as current: `cross_check` removes it while no count of the running code exists and computes it again
once `build_change_summary` has written the counts (the versions and the time of the count are part of what the
answer is made from; a test holds both). Run on the copy after `build_change_summary 55` (4 rows) and
`build_change_summary 56` (700 rows written, none refused, 98 seconds): `cross_check 56 --check change-counts`
computed 574 in 51 seconds. Before, as stored in the main database for the `diff-0.2` counts (read without
writing): 371 agree, 166 within tolerance, 37 disagree. After, for the `diff-0.3` counts: 374 agree, 168 within
tolerance, 32 disagree, none because counts do not add up. Pairing without order finds more unchanged paragraphs
than the first way in 61 dossier-languages (169 paragraphs in 48 dossiers) where it was 63 (218 in 48). 56K1698 in
Dutch, the example of the entry above (36 paragraphs that differed by a line-end hyphen only): the first way now
counts 87 unchanged and the second 88, within tolerance; in French both give the same four counts. The other
checks were not run on the copy.
(2) Both directions. A reviewer's drawn sample found paragraphs for which the direction mattered: where a word
with a hanging hyphen stands several times and the two printings end a line at another of them, the paragraph was
unchanged with one version named first and reworded with the other, or another number of words was set aside
(the reviewer's script, 30,000 drawn pairs: 13 with another number; none in the 704 stored comparisons). Cause:
the alignment of two word sequences is not the same in both orders. The two paragraphs are now aligned in both
orders when either holds a word broken at a line end, and the alignment that leaves fewer words apart is taken
(when both leave as many, the one that starts from the paragraph that sorts first), read from the side it was
asked from. After the change the same 30,000 pairs give none, a test draws 1,500 pairs and holds the row kind
and the number set aside in both directions, and the two cases the reviewer gave and a third built like 56K1766
are tests. `build_change_summary 55`
and `56` were run again with this code: all 704 rows hold the same seven figures as before it, so every total
above stands.
(3) The refresh and a pending bill's main document. Such a document is owed by every later run until it is
obtained, and texts owed are asked for first. Five that never answer (a file that is not online yet) would
have reached the limit of five failed requests in a row at the start of every later run, before any new number
or open dossier was looked at (shown by a reviewer with the test fakes). Now a text owed that failed goes behind
those never asked for, the one that failed longest ago first, and that limit ends the step of the texts owed
only: the run goes on with the new numbers, where a site that answers nothing ends it after five more. And a
main document whose file is in the archive and could not be read (five main documents of legislature 56 have
more than 600 pages) is not read again each time the dossier's page changes, which would have made each such
night a night with a failed step; it keeps its review item, and `import_texts --scope main` reads it again after
the reader has changed. An archived answer that was not the file is still asked for again. Five tests with the
fakes; not exercised on real data.
(4) Smaller: the requirement that both figures stand "wherever the counts of a dossier are shown" said more than
the pages do; it now names the dossier's page, the comparison and the JSON, and the totals in the overview of a
legislature (the table of all dossiers there gives the four counts only). The comparison page counts the places
divided in the pass that divides them; the largest page (56K909, about 1,300 paragraphs) still takes about 2
seconds through Django's test client (2.0 s in Dutch, 1.7 s in French, best of three), as before this pass.
Not checked in this pass: PostgreSQL, the containers, a browser; the refresh on real data; the cross-checks
other than the counts (not run on the copy); the main database (`var/dev.sqlite3`) was read, not written: after
the merge it needs the commands above, and until `cross_check` has run again its `/checks/56/` shows the answers
about the `diff-0.2` counts, each with that name, or none where the counts are gone.

2026-12-26, a correction to the entries of work items 23 and 24 above, with the figures of the full runs of 25
December 2026 on the local database (`var/dev.sqlite3`); the runs were not made again for this entry and nothing
was asked of the site for it. `import_amendments 56` asked for 804 of the 807 amendment sheets listed (2 have no
file, 1 is listed over the size limit): 804 requests, none failed, no answer unreadable. 619 sheets were read in
full, 156 in part and 29 gave no amendment; 5,397 amendments were read and 566 were found and not read, which is
9.5% of 5,963. The trial of 20 sheets had 4 of 220 not read (1.8%), so the trial understated how often the reader
refuses. 208 dossiers now have both a comparison and at least one amendment read. `import_texts 56 --scope main`
stored 1,516 main documents in 1,515 requests, none failed; 5 PDFs of more than 600 pages were not read, 47 are
listed over the size limit and 4 dossiers list no file. The sentences above that say the other 784 sheets wait to
be asked for, and that the main documents were read for 15 documents only, describe the state before these runs.

2026-12-26, work item 21 (deployment kit: stack for a server, backups and restore, readiness check, smoke test,
runbook, operations page), on branch `feature/deployment-kit`. **Nothing was deployed and nothing ran on a server:
no server exists, and the authoring machine has no Docker, so no image was built and no container was started.**
No request was made to the Chamber's site. The work was done in two sessions on 25 and 26 December; the second
read the logs of the first, found the scripts unchanged since those runs, and repeated what is marked "again".
The programs a server would have were run as stand-alone programs from their release pages: Caddy 2.11.9, restic
0.18.0, shellcheck 0.12.0, Docker Compose v5.8.1 (its `config` command only) and PostgreSQL 16.2 (the `pgserver`
package), called "the scratch PostgreSQL" below.
Tests: 775 run on SQLite in memory (739 pass, 36 skipped: they need PostgreSQL, symbolic links or file modes),
and the same 775 on the scratch PostgreSQL (764 pass, 11 skipped). 73 of them are new (`tests/test_deploy_kit.py`,
`tests/test_deploy_check.py`); those also pass with dash as `sh` (again). `makemigrations --check --dry-run`: no
changes. `openspec validate add-deployment-kit`: valid (with warnings that six requirements are long).
What was run, and on what:
(1) The fault that started it (again): with static files collected as the `Dockerfile` did, public mode off, the
start page in public mode fails with `Missing staticfiles manifest entry for 'reader/site.css'`; collected in
public mode it answers 200 and names `/static/reader/site.c0515266dc2a.css`, and with public mode off the same
files are served as `/static/reader/site.css`. The image now collects in public mode. Not seen in an image.
(2) Stack files (again): Compose's `config --quiet` accepts `docker-compose.yml` and, with `POSTGRES_PASSWORD`
and `SITE_URL` set, `docker-compose.prod.yml`; without either it refuses with `required variable … is missing a
value: set … in .env`. The services are `db migrate web proxy` (and `import` with its profile); only `proxy`
publishes ports (80, 443 and 443/udp); `db`, `web` and `proxy` restart unless stopped; every service logs to the
journal; the volumes are `parliamentgit_pgdata`, `_archive`, `_caddy_data`, `_caddy_config` (and `_bulk`).
(3) Proxy (again): `caddy validate` says `Valid configuration`. Caddy with the kit's file (three lines changed
for a laptop: ports 8443 and 8082, the upstream on 127.0.0.1, no trust store) in front of `runserver` in public
mode on the scratch PostgreSQL with the day's data: `smoke-test.sh https://localhost:8443 --insecure --dossier
56K0714 --legislature 56` printed `All 24 checks passed` (20 without the two options, first session). The start
page carried once each `Strict-Transport-Security: max-age=3600`, `X-Content-Type-Options: nosniff`, the content
security policy and `Referrer-Policy: same-origin`, and no `Server` header; the style sheet was answered 200 with
`max-age=315360000, public, immutable`; plain http was answered `308` to the https address. With the application
stopped the proxy answered `502` with `Retry-After: 60` and its own sentence, and wrote no line about the request.
With debug logging switched on for the trial, the 62 lines about one request held method, host and path and no
address, client name or cookie; without the rule every one held the address. One debug line of a TLS handshake
held the address as a field of its own: the rule now removes that field too (0 lines afterwards), and a test
refuses a `debug` line in the file, because one more debug line (an event) holds the address where no rule
reaches. No certificate was asked of Let's Encrypt.
(4) Scripts (again): shellcheck finds nothing in the four files of `docs/deploy/`. The path guard of `restore.sh`
refuses an empty path, the root itself, `..`, a relative path, a name that only starts like the root, and an
empty, relative, missing or top-level root; `clean` removed a scratch folder and left a file outside it; the
database step without `--replace-live-database` called nothing; `backup.sh` named each of six missing settings
and called nothing. Skipped on Windows, left to the checks on GitHub: a symbolic link that leads out of the root,
and the executable mode of the scripts (set in git).
(5) Readiness (again): `manage.py deploy_check` on the local copy (`var/wt/dev.sqlite3`, SQLite, 1,963
dossiers) ends with an error and lists public mode off (E001), not PostgreSQL (E002), no completed refresh
(E008), no check-in address (E009), five warnings of Django's own and the two notes (no contact address sent to
the Chamber, report form closed). On the scratch PostgreSQL with the same data in public mode: E009 alone; with
a check-in address set, `Ready: …` and exit status 0, the two notes still printed; with the site's name missing
from the allowed hosts, E010. The one refresh row of that database was written by hand for the trial. `check
--deploy` without a database is unchanged.
(6) Moving the data (first session; the row counts and file sizes were read again from its files): route A,
`dumpdata` of the local copy to one file of 167 MB in 233 s and `loaddata` into the scratch PostgreSQL in 1,951
s while the laptop did other work: `Installed 1208606 object(s)`, the same number of rows in each of 29 tables;
then the search index, 1,086,117 rows (132 s by the session's notes). Route B, without the texts: a file of 99
MB with 37,045 rows (65 s and 95 s by the notes), then `import_texts` for a slice of 40 dossiers with every
connection outside the machine refused: 654 s, 127 texts with 132,710 paragraphs, the same paragraphs in the same
order as in the local copy, no request failed, and the command's usual error for one document of 645 pages.
Route B was not run in full; `docs/DEPLOYMENT.md` recommends route A.
(7) Backup (restic into a folder, the scratch PostgreSQL in the place of the database container, a stand-in for
`docker`): the first backup of the day's data took 86 s (dump 980 MiB, 175 MiB stored; archive 5,434 files of
1.19 GiB, 953 MiB stored; repository 1,130 MB). A second into the same repository the next day (again) took 20 s:
148 new archive files, repository 1,205 MB, three kinds of copy kept twice, `no errors were found`. A dump made
to fail half-way ended the script with `FAILED while dumping the database into the repository` and stored no
copy. 420 nights in a row on small stand-in data left 120 of 1,260 copies: for each of the three kinds the last
30 nights and the last night of each of the 10 months before.
(8) Restore: the drill passed twice on the full data, in 228 s and (again) in 175 s: 5,434 and then 5,582 files
each with the digest it is named after, 3,240 stored copies of the restored database each with its file, 1,963
dossiers, 5,304 documents, 1,270 texts, 1,170,291 paragraphs, 2 releases, nothing left below the restore root;
the free disk space was 3.2 GB lower at the lowest point. A stored copy missing from the archive and a damaged
file of the repository each stopped it with an error. The steps of a real restore (first session): `fetch` 26 s,
`database --replace-live-database` 61 s with the old database kept under a dated name, `archive` 136 s (41
files before, 5,434 after, all verified), `clean`.
(9) Disk, for `docs/OPERATIONS.md`: the archive folder 5,582 files and 1.21 GiB on 26 December (it was being
filled meanwhile; the copy of the database names 3,240 of them, 677 MB); the database 841 MB in PostgreSQL with
its search index, 941 MB as a SQLite file.
Not run by anyone: Docker (the image, both stacks as containers, the health checks, the journal log driver),
systemd (the three timers and their units), the journal's 14-day rule, restic against an S3 bucket, the scripts
as root on Linux with a real volume, a certificate from Let's Encrypt, a check-in sent to a monitor, and the new
steps of the automatic checks on GitHub, which were written without a run. The memory the stack needs and the
time of the first build were not measured.

2026-12-26, work item 21 after three independent reviews, and after the main line (work item 29) was merged into
the branch. **Still nothing deployed, no server, no Docker on the authoring machine, no request to the Chamber's
site.** The reviews reported twelve findings, eleven different ones; each was reproduced before anything was
changed, and none was rejected. Tests: 869 run on SQLite in memory (831 pass, 38 skipped) and the same 869 on the
scratch PostgreSQL (857 pass, 12 skipped); 115 of them are in `tests/test_deploy_kit.py` and
`tests/test_deploy_check.py` (73 before the reviews). `makemigrations --check --dry-run`: no changes. `openspec
validate --all`: 28 passed, 0 failed (warnings about long requirements). shellcheck 0.12.0 finds nothing in the
four scripts. What was wrong, what changed, and what was run:
(a) The path guard of `restore.sh` did not hold under bash. Started as `bash docs/deploy/restore.sh clean <folder>`
with a restore root that did not exist, the script printed the refusal and then removed the folder (reproduced in
a scratch folder): the guard ran inside `$( … )`, where bash started under its own name does not end the script,
and went on with an empty root. Statement (4) of the entry above was true for `sh` only. No refusal passes through
a command substitution any more, a test refuses one, and the guard cases run with `sh` and with bash: with an
empty, relative, missing or top-level root, `clean`, `fetch`, `archive`, `database` and `drill` stop before they
call anything.
(b) `RESTORE_ROOT` written in the settings file was used by the drill only. Every step reads it there now, and a
line there wins over the environment. The default is `/var/lib/parliamentgit-restore`: Debian 13 removes what has
lain 30 days in `/var/tmp` (its release notes, section 5.2.1; not observed on a server).
(c) `restore.sh database … --replace-live-database` stopped the site, moved the live database aside and then
loaded; a load that failed left the site stopped on a half-loaded database and said nothing more. It now loads
the dump into a new database beside the live one while the site stays up, and only after a complete load stops
the web service and exchanges the two names in one transaction. Run on the scratch PostgreSQL with restic 0.18.0
and a stand-in for `docker`, with the script as committed: `fetch` 20 s; the step 44 s, the same 1,170,291
paragraphs, 1,086,117 index rows, 3,240 stored copies and 1,963 dossiers, the earlier database kept (818 MB); a
dump cut off after 300 MB, started with bash, refused in 11 s with `The live database parliament was not
changed`, the half-loaded copy removed and the databases as before; the way back the runbook gives (stop, two
renames) run as written. An exchange whose second rename cannot be made leaves the first undone (two empty
databases). A failing load, exchange and stop are tests with a stand-in. The drill, a fourth time: 134 s, 5,582
files, the same rows, nothing left. A full disk was not produced, and no real `docker compose stop` or `start`
ran.
(d) After an update the tool container would have run the old code: each of `web`, `migrate` and `import` built
an image of its own, `docker compose up --build` builds what it starts, and `import` is in a profile. The three
now run one image, `parliamentgit-app`, built by `migrate`. **Not run: there is no Docker here.** It rests on
Compose's `config --images` (three times `parliamentgit-app` in both stack files), Docker's documentation and
Compose's source; the automatic checks on GitHub gained a step that adds a file, updates and asks the tool
container for it, and that step has never run.
(e) `deploy_check`: the line it prints on success said "the archive holds the stored copies" after reading ten
files. It now looks for the file of every stored copy (3,240 in 0.4 s on the local copy), reads the five oldest
and the five newest, and says exactly that; with an empty archive folder it answered `3240 of 3240 stored copies
have no file`. On a database without tables it ended in a traceback; it now answers `readiness.E003` with the
migrations and leaves the checks that read tables for the next run (seen on an empty SQLite file, and on the
scratch PostgreSQL after the merge: `1 migration(s) are not applied: crosscheck.0001_initial`, then, after
`migrate`, `Ready: …` in 2 seconds). Two hints named a section of the runbook that does not exist; a test now
looks up every section a hint or a document names. The specification lists the refusal for a site name that is
not among the allowed hosts and for a warning of Django's own checks.
(f) `smoke-test.sh` against an address nothing listens on printed `status 000` and a stray line of `grep` where
the runbook quotes `no answer`; it prints `no answer` on every line now (seen: `15 of 15 checks failed`).
(g) The runbook installs git and curl before it uses them (expected from Debian's and Docker's documentation, not
tried on a server), and its check of the journal rule prints only the two lines in force.
(h) From the main line: `manage.py cross_check <legislature>` is in the runbook (step 5) and the operations page
as an optional step that makes no request, and `deploy_check` names it after `Ready:` as something it did not
look at. On the scratch PostgreSQL it was run for one dossier (56K0714: 10 rows in 10 s, 1 s when run again); the
whole legislature was run on SQLite only (the entry of work item 29 above), and never in a container.
Unchanged from the entry above: everything listed there as not run by anyone. The steps added to the automatic
checks on GitHub, old and new, have still never run.

2026-12-26, work item 25 (votes of a whole legislature, `manage.py import_votes`), on branch `feature/bulk-votes`:
833 tests run on SQLite in memory (804 pass, 29 skipped as before), 79 of them new, all on reports and lists built in
the tests (`tests/vote_fixtures.py`): both layouts of legislature 56, an electronic count, a result applied to further
questions, counts per language group, a report without an annex, names that do not add up, a file that is no report.

Changed after an independent review on the same day (15 of the 79 tests; the reader is now `vote-reader-0.2`, and
every figure below was taken again after the change):

- A file that was refused is no longer counted as read. Before, a sitting answered with a block page was marked "up
  to date", never asked for again, and a second run ended without an error; so did a second run over a sitting with a
  vote stored as not read. Now the next run asks for a refused sitting again (a newer reader first tries the stored
  copy), and every run prints and ends with an error on what is stored for its range as refused or not read, whichever
  run stored it. On the copy: `import_votes 56 --archive-only` run twice ends with an error both times and names
  sitting 81 (2 votes not read); the second run reads nothing. Before the change, the review found, the same second
  run printed "not read: 0" and ended without an error.
- A page without the date line of a sitting is refused. Before, 14 paragraphs of a maintenance notice were stored as
  "read: the report numbers no vote". All 17 reports measured print the line.
- A printed question is given to a vote only when nothing but the sentences of the voting stands between it and the
  vote's marker (so it is in all 456 questions of the 17 reports measured: 4 paragraphs from question to marker when a
  result is applied, 6 when a vote is taken). Before, a question that was not voted on by name stayed pending and was
  given, with its document number and kind, to the next vote under the heading. Now it is listed with the sitting, and
  a vote that follows it without a question of its own gets no document number and no kind, not from the heading
  either.
- A note in brackets is given to a vote only within 8 paragraphs after its counts and before the next numbered speech
  (in the 17 reports, 2 to 4 paragraphs stand between the counts and each of the 38 notes: the result, and the
  question about reasons for abstaining). One printed elsewhere is listed with the sitting and attached to no vote.
- A bracket with a number of more than three digits after the stroke, such as "(2024/2025)" or "(2019/1937)", is not
  stored as a document of a dossier and is listed with the sitting (the document numbers of the trial go up to 46).
- The pages and files no longer say that a vote "settled" its question: vote 2 of sitting 155 is read and its printed
  result is that the quorum was not reached. They say "put to".
- The specification said that a run goes on from a stored list when the Chamber's list cannot be obtained. The command
  stops, as before; the specification now says so, and the error names `--archive-only`.

On the 15 trial files the changed reader gives the same 340 votes, 489 questions, references, kinds, results and 32
remarks as before, compared row by row with what version 0.1 had stored, and leaves 0 texts unplaced. The three rules
on questions, notes and brackets therefore rest on built reports only: no real report has exercised them yet.

**A trial, not the legislature.** 17 requests were made to the Chamber's site through the bounded fetcher (one per 5
seconds): the list of sittings twice and the reports of 15 sittings of legislature 56, chosen by hand to be spread
from July 2024 to December 2026 (sittings 1, 4, 19, 30, 45, 52, 62, 80, 81, 88, 100, 123, 139, 151, 155). They are
not a random sample, so the rate below says what the reader does on these 15 and is no estimate for the other 143.
**The full fetch (about 159 requests, 18 to 19 minutes) was not run.**

What the first reader (built on two reports of legislature 55) did on the 15: it stopped on 7 (the names of the last
vote run on into a script the site appends to the file, sitting 19; an electronic count without names, sittings 62 and
80; a question that names the earlier vote by its number, sitting 123; no date found where the report starts with a
table of contents, sittings 139, 151 and 155), and on sitting 88 it returned 54 marked votes and no list of names
without saying so, because the heading of the lists is printed with its two languages the other way round. It read
the names of 52 of the 340 votes.

What `import_votes 56 --archive-only` stored from the same 15 files on a copy of the local database (6 seconds, no
request; it ends with an error because of the 2 votes of sitting 81, as designed):

| | |
|---|---|
| Sittings the Chamber lists for legislature 56 | 159 (151 "definitieve versie", 7 provisional, 1 not available yet) |
| Sittings read | 15 (3 of them number no vote) |
| Votes found | 340 |
| Votes read: names add up to the printed counts at the vote and with the list | 338 (335 by name, 3 electronic counts, which print no names; one vote prints counts per language group) |
| Votes not read | 2, both of sitting 81, whose report prints the votes with counts and has no annex of names |
| Ballots (one per printed name) | 46,043 |
| Questions put to those votes | 489 (149 of them by applying the result of an earlier vote) |
| Questions that print the number of exactly one stored dossier | 457 (317 in the question, 140 in the agenda heading), on 102 dossiers |
| of more than one stored dossier / of a dossier that is not stored | 0 / 0 |
| Questions that print no document number (27 motions, 5 others) | 32 |
| What was voted on, by the printed words | amendment 311, whole text 36, motion 27, point 6, not stated 109 |
| Printed remarks about a member's vote, stored and never applied | 32, on 30 votes |
| Texts the reader gave to no vote (listed on the page of the sitting) | 0 |

The same reader on the two stored reports of legislature 55 (sittings 272 and 304) gave, when both were run on 2026-12-26, the 88 votes of the first
reader with the same names and counts; the three roll calls of the case files are untouched.

Cross-check (`cross_check 56 --check vote-numbers --check vote-totals`, 2 to 3 seconds for both, a second run computes
nothing): a second program method that reads the file as plain text finds the same vote numbers as the reader in 14
of the 15 sittings and disagrees on sitting 81 (two votes marked, no list); for the 11 sittings with a vote that was
read, the stored ballots, the counts printed at the vote and the counts and names in the annex give the same figures
for all 338 votes; 4 sittings have no vote read and are not comparable. This is agreement of two programs that share
the file: a misprinted name, or a member the Chamber lists under the wrong answer, cannot be found this way, and no
person has compared a vote with the report.

Pages and files on that copy, through Django's test client, best of three: list of sittings 0.05 s; the sitting
with the most votes (68 votes, 371 kB) 0.14 s; Votes page of 56K1405 (76 questions put to 46 votes, 305 kB)
0.12 s; `/downloads/votes.csv` 489 rows, 0.4 MB, 0.12 s; `/downloads/ballots.csv` 46,417 rows, 9.3 MB, 1.2 s (it took
4.5 s before the file was made from plain values instead of one object per row; the bytes are the same);
`/api/v1/legislatures/56/votes/?page_size=200` 0.04 s. `import_votes 56 --dry-run` then prints: 159 listed, 15 up to
date, 1 not available, "to ask of the site: 1 list and 143 report(s), about 16 min 46 s at one request per 5 s" and
"votes stored as not read in the range: 2; a run ends with an error while a vote is not read or a file is refused".

Not done and not checked: the full fetch, so every figure above is of 15 sittings; a database without these 15 copies
asks for 158 reports. The reader was written while looking at the trial files and its fixtures were built afterwards,
so the tests pin what was found, not what the other 143 reports may print. The Chamber's `robots.txt` was not read
again for this item. A printed number is read as a dossier of the sitting's legislature; a report that cites a
document of an earlier legislature would be shown under the wrong dossier (none seen). Remarks are stored only when
printed in brackets right after a vote; a correction made in a speech, or in a bracket after a speech, is not attached
to its vote (the bracket is listed with the sitting). A bracket such as "(2024/25)", with a short number after the
stroke, would still be read as a document of dossier 2024. A refused file is asked for again by every run until it is
read, one request each time; five refused answers in a row stop a run, and a run of five sittings whose reports the
reader refuses for a reason of its own needs `--from` to get past them. When a report is asked for again (another
state in the Chamber's list, or `--refetch`) and the answer is refused, the votes read from the earlier copy are
removed until a run reads the report. Because the 2 votes of sitting 81 cannot be read, every run over that sitting
ends with an error. No change event "vote stored" is recorded (the event table belongs to a
dossier and a refresh run), so feeds and "recent changes" do not show votes. The checks of sittings are on the
sitting pages and the checks page and not in `/downloads/cross_checks.csv`. Committee votes are not read. No name is
joined to a person or a political group. `docs/DEPLOYMENT.md` does not mention `import_votes` yet (the file is being
changed on another branch). PostgreSQL, a browser and the containers were not used; the ballots file of a whole
legislature (about ten times the trial) was not measured.

2026-12-26, work item 25 brought up to date with the main line (work items 19b, comparison line ends, and 21,
deployment kit, both merged into `main` first), on branch `feature/bulk-votes`, no request to any site. Three files
had to be joined by hand, each keeping both sides: this file (the layout paragraph, and the entries above in the order
in which they reached the main line, this item's last), and the specifications of the change overview and of the
comparison (the requirements on line ends and headings beside those on the coverage of votes and on the dates of
votes; the comparison page says of amendments and votes only what is not stored for the dossier). The migrations
needed no change: the main line added `legislation.0009`, this branch `sources.0007`, `proceedings.0002` and
`crosscheck.0002`, no number is used twice and `makemigrations --check --dry-run` finds no change. The plan keeps one
row per item. 987 tests run on SQLite in memory and pass (38 skipped: they need PostgreSQL, a saved page, or what
Windows does not have), 2 of them new; `openspec validate --all` passes (29).

Added with the merge, because `docs/DEPLOYMENT.md` and `docs/OPERATIONS.md` are now on this branch (the entry above
says the runbook does not mention the command; it does now): the runbook has a section "Reading the votes of the
plenary" among the bulk steps (what the command stores, one request per 5 seconds, the dry run, the options, when it
ends with an error, that the nightly refresh does not read votes), step 5 prints the plan of the votes after that of
the amendment sheets, and the owner's page names the command as an optional step after a plenary sitting.
`deploy_check` names the votes after `Ready:` in its line `Not looked at:`, as optional and as a step that asks the
Chamber's site, with the dry run; it still does not ask whether votes were read. The smoke test was left as it is:
`/sittings/<legislature>/` answers "not found" on a site where the optional step was not run, so asking for it would
fail a deployment that is in order.

On the copy of the local database (`var/wt/dev3.sqlite3`, SQLite; the 15 trial sittings of the entry above): `migrate`
applied `legislation.0009`; `build_change_summary 56` wrote 700 rows for 350 dossiers in 94 seconds (`diff-0.3`,
`summary-0.3`), after which the coverage gives 103 words broken at a line end and 1,323 places where a block was
divided, beside the unchanged figures of the votes (15 sittings read, 338 votes read, 2 not read, 46,043 ballots, 489
questions, 102 dossiers); `cross_check 56 --check change-counts --check vote-numbers --check vote-totals` ran in 53
seconds (change counts: 574 compared, 374 agree, 168 within the tolerance, 32 disagree; the two checks of sittings as
before: 14 of 15 and 11 of 11 agree). `import_votes 56 --dry-run` prints, as before the merge: 159 listed, 1 not
available, 15 up to date, "to ask of the site: 1 list and 143 report(s), about 16 min 46 s at one request per 5 s",
2 votes stored as not read. Through Django's test client every page asked for answers 200: `/sittings/56/`,
`/sittings/56/155/`, `/d/56K1405/votes/`, `/overview/56/` (with the figures of both items), `/checks/56/`,
`/downloads/` (with `votes.csv` and `ballots.csv` beside the files of the main line), `/d/56K1550/compare/` (with the
note on line ends; no vote of the 15 trial sittings prints that dossier's number, so no line about votes) and
`/d/56K1405/compare/` (with the dates of its votes and the note on line ends).

Not done: the full fetch of the votes (143 reports, about 17 minutes of requests) is still not run, so the section
of the runbook describes a run nobody has made; nothing ran in a container, on PostgreSQL or on a server.

2026-12-26, work item 28 (why it changed: what the documents print under an article number), on branch
`feature/why-it-changed`, merged with the main line after work item 25. 1,035 tests run on SQLite in memory and pass
(38 skipped: they need PostgreSQL, a saved page, or what Windows does not have); 49 of them are this item's
(`tests/test_passages_sections.py` for the three readers on written blocks, `tests/test_discussion.py` on built PDFs
through the bounded fetcher's stand-in, one in `tests/test_deploy_check.py`). `openspec validate add-why-it-changed`
passes; `makemigrations --check --dry-run` finds no change.

Requests to www.dekamer.be for this item, 20 in all, through the bounded fetcher (one per 5 seconds): 18 committee
reports from 09:35 to 09:38 local time, by a script that called `legislation.bulktexts.read_document` (the function
`import_reports` calls; the readings were made afterwards by `read_discussion` from the stored text), and 2 by
`import_reports 56 --limit 2` itself, the one live run of the command (started at 11:04:54, while the brief asked for
no request before 11:05: the first request may have gone out a few seconds before 11:05; both answers are logged at
11:05:18 and 11:05:25). Of the 20: 17 have a discussion of the articles that was read (388 passages, 26 of them in a numbering
that is not established, 485 vote sentences) and 3 print no article heading (one of them a report on a resolution);
none was refused or read in part. This is the read rate of a trial chosen by hand, not of the legislature.

On a copy of the local database (`var/wt/dev2.sqlite3`, SQLite, a laptop): `migrate` applied `crosscheck.0003` (since the
merge with work item 26 `crosscheck.0004_document_parts`) after the main line's migrations. `read_discussion 56` read the 1,698 stored main documents of bills in 3 min 45 s: 597
read, 107 read in part (article headings in the memorandum outside a commentary, which sections-0.2 counts as not
read), 989 without an article heading in a part that is read (mostly members' bills and resolutions), 5 refused;
16,817 passages, 3,799 of them in a numbering that is not established. Parts with passages: 581 commentaries shown
beside changes and 23 listed only; 53 opinions shown (numbers of the preliminary draft) and 98 listed only; 16 parts
of reports shown and 1 listed only. Of the 10,496 Dutch and 10,205 French paragraphs reworded or removed between the
earliest and the latest version of the 350 comparisons, 7,074 and 6,789 have at least one passage beside them.
`cross_check 56 --check document-parts` (12 seconds): 226 compared, 207 agree, 16 disagree (8 where the headings put
a preliminary draft on more pages than the bookmarks, 5 drafts and 1 opinion the headings do not find, 2 bills on more
pages), 3 not comparable (no bookmarks). `import_reports 56 --dry-run`, run before the `--limit 2` run: 504 reports
listed for 339 dossiers with a comparison, 18 up to date, "to ask of the site: 483 request(s), about 90 min 58 s at
one request per 5 s", 3 listed as larger than 8192 kB (the figures after the review are below). `coverage 56` prints
the figures above beside the earlier ones.

The comparison page, timed through Django's test client on the three largest comparisons (Dutch), with and without
the lines under the paragraphs, two runs each: 56K909 (1,202 paragraphs, 435 lines) 2.68 and 3.29 s without, 2.80 and
3.01 s with; 56K1405 (1,113 paragraphs, no line) 1.31/1.35 s and 1.48/1.27 s;
56K743 (1,058, 58 lines) 1.35/1.43 s and 1.38/1.34 s. The difference is within the noise, so nothing is precomputed
for the page. The compare and Discussion pages of the 16 dossiers whose report was read answer 200; 56K1845 shows
"Printed under this article number: the commentary (document 001, p. 14) · the Council of State (numbers of the
preliminary draft) (document 001, p. 78) · the committee report (document 002, p. 11)" under a paragraph of article 8,
and the three passages are about that article (read by the builder of this item, one paragraph, not a hand reading).
`/downloads/passages.csv` had 17,205 rows (8.9 MB, 4.4 s), `/downloads/committee_votes.csv` 485.

Fixed on the way: the coverage count of reports listed for compared dossiers compared a document's id with a
dossier's id; the JSON helper for vote sentences had the name of the plenary-vote helper of work item 25, which the
merge would have replaced. Not done: the full fetch of the remaining reports (481 on this copy, about 91 minutes); the reading by hand of
about 30 reports that the plan asks for before anything is shown (the pages are built, carry the software warning,
and are live in the working copy); article headings in a memorandum without a commentary heading are counted and
not read; nothing ran in a container, on PostgreSQL or on a server.

2026-12-26, work item 28 after review, same branch. Fixed, each with a test that failed first: the article a changed
paragraph stands under is now one of its version's own (an article heading quoted from another act opened an article
of its own, such as "Art. 14/3" in article 6 of 56K1785, and where a heading was not read, such as "Art 19" without
its full stop, the paragraphs in between are now under no article, as are those between two headings of the same
number, such as a quoted article 7 before the text's own article 7, or a number printed twice); an opinion of the Council of State is listed and
shown beside no change, and its note says "divided alike" only when both texts print the same chapters (chapters in
one of them only counted as alike before); vote sentences before an article heading in the same block are read, and
those under a part this reader does not read are counted in a note and make the report read in part; two articles
"4/1" and "41" no longer share an id on the Discussion page; the overview sums only counts made by the running code
after the last reading, and counts what waits for `read_discussion`; and nothing of the discussion is shown unless
`DISCUSSION_SHOWN=1`. Versions: `reports-0.2`, `basis-0.2`, `discussed-0.3`. 1,048 tests run on SQLite in memory and
pass (38 skipped), 13 more than before the review; `makemigrations --check --dry-run` finds no change and
`openspec validate --all` passes 30 of 30.

On the copy `var/wt/dev2.sqlite3`: of the 702 earliest versions of the 350 comparisons (Dutch and French), 20 print an
article heading that the new rule leaves out (quoted articles, and printed numbers out of turn such as a second
"Art. 125" in 56K1914) and 16 skip a number where a heading was not read; 376 of their 64,819 paragraphs stand under
another article than before, 138 of them now under none. `read_discussion 56` read everything again in 3 min 27 s
(and counted again in 2 min 34 s after the rule for two headings of one number): the
1,698 main documents as before (597 read, 107 in part, 989 none, 5 refused; 16,817 passages, 4,274 in a numbering not
established), the 20 reports 17 read, 2 read in part (56K0129003 with 96 and 56K0145006 with 65 vote sentences under
the considerations and requests of a resolution), 1 with no article heading; 388 passages, 485 vote sentences. Parts
with passages: 581 commentaries shown and 23 listed; 151 opinions listed and none shown (31 whose draft and bill print
the same number of articles divided alike, 20 neither divided, 6 divided differently, the rest of other numbers);
16 parts of reports shown and 1 listed. Reworded or removed paragraphs with a passage beside them: 7,037 of 10,496 in
Dutch and 6,773 of 10,205 in French; in 56K1785 the two changed paragraphs of article 6 now have its commentary beside
them. `coverage 56`: 0 comparisons waiting for `read_discussion`. `import_reports 56 --dry-run` (4 s): 504 listed, 20
up to date, "to ask of the site: 481 request(s), about 90 min 35 s", 3 larger than 8192 kB; on a database without the
trial reports at most 501. The comparison page (Dutch, two runs each, switch off then on): 56K909 2.48/2.32 s and
2.51/2.30 s (432 lines), 56K1405 1.13/1.07 and 1.07/1.14 s (no line), 56K743 1.15/1.11 and 1.14/1.18 s (58 lines).
No request was made to any site for this review.

2026-12-26, work item 26 (person lookup), on the copy of the local database `var/wt/dev.sqlite3` (SQLite), never on
`var/dev.sqlite3`. Requests: 25 to `data.dekamer.be` through the project's fetcher, none to any other host: 7 by hand
while the reader was written, 08:32–08:35 UTC (the service's description of its interface, a search by name and the
record of one person, looked at once to see what the service holds, plus two lists and two bodies; none of these
answers was stored in the database, and the code never asks for the record of a person), and 18 by `read_register 56`
at 08:50 UTC (two lists, the plenary assembly and 15 political groups; every answer stored as a snapshot). It read 177
lines of seats and 190 of group membership; 10 lines named nobody (the service's placeholder ". , N") and were listed
as not read. Every answer carried the notice "De beschikbare gegevens zijn niet noodzakelijk up-to-date en compleet.
De gegevens die in de huidige fase op deze site gepubliceerd worden, zijn test-gegevens."

`migrate` applied `crosscheck.0003` (`people.0001` was applied earlier on the same copy). `match_names 56` ran in 4.3
seconds: a roster of 177 persons, of whom 150 have a member key of the dossier pages and a number of the register,
joined by the full name (the two numbers are equal for 129 and differ for 21), none a member key only and 27 a number
of the register only (persons who left the Chamber or became ministers, whom no stored dossier page links); four
persons the register lists only under a group named "ZZZ" are not on the roster. 443 distinct printed texts in 5,958
amendments of the 804 sheets read:

| Where printed | Printed (distinct) | matched | ambiguous | government | not a name | none |
|---|---|---|---|---|---|---|
| Signature lines | 14,461 (244) | 14,302 (210), 98.9% | 0 | 52 (8), 0.4% | 8 (5), 0.1% | 99 (21), 0.7% |
| Names in headings | 8,484 (199) | 8,400 (157), 99.0% | 34 (2), 0.4% | 0 | 42 (37), 0.5% | 8 (3), 0.1% |

The 21 signature texts nobody has: 10 (59 lines) print a family name of the roster with another given name, the
spelling of the sheet ("Sofie De Wit", 21 lines, beside "Sophie De Wit"; "Christophe D’Haese", 12; "Piette Jadoul",
5); 1 (5 lines) is part of a longer name ("Claire Hugon" beside "Claire Hugon Lecharlier"); 10 (35 lines) come near
nobody: misspelt family names ("Oskar Seuntjes", 16; "Achraf El Yaklhoufi", 9) and six texts of the sheets that the
amendment reader took for signatures ("Comité CONEGO (militairen);"). The eight government texts are the signatures of
three members of the government in Dutch and French (the prime minister among them), joined to no member; two of the
three are on the roster, because the register lists them in the plenary assembly of legislature 56 before they joined
the government. The two ambiguous heading names are "Prévot" (32 times: two persons of that family name sat) and
"Vandenbroucke" (2). Matched texts: 211 by the full name, 156 by the family name alone (all of them heading names).
Nobody has read the matches; a sample was looked at in the output of the command, not checked against the PDFs.

The ballots: this copy holds no vote of legislature 56 (the 15 trial sittings of work item 25 were read into the copy
`var/wt/dev3.sqlite3`). That copy was opened read-only (SQLite `mode=ro`) and its 168 distinct names under the votes
of legislature 56 (46,043 ballots of 335 votes by name in 11 of the 15 sittings) were matched by `match_printed_name`
against the roster above: all 168 matched, by the full name, each to another person; 9 persons of the roster are under
no stored vote. Nothing was written to that copy, and the ballot pages were exercised by the tests only.

`cross_check 56 --check sheet-signatories` (the whole command 7.7 seconds; the other checks were current): 804 sheets
compared; the signatories of 706 agree with the authors of the dossier page, 13 disagree, 85 were not compared (31
sheets with no signature line read, 29 with a signature line not joined to one person, 22 where the page lists more
persons and an amendment has no signature line read, 2 with a page line without a key not joined, 1 page that lists
no author). The 13 disagreements were listed; three were opened and are differences of the two sources themselves
(56K1181003: every amendment is signed by Leentje Grillaert, the page lists Tine Gielis; 56K0300011: an amendment is
signed by Sofie Merckx, whom the page does not list; 56K0261002: the page lists four authors who sign no amendment).

Through Django's test client: `/d/56K1181/amendments/` (88 links to member pages, 0.36 s), `/m/07950/` (204 signature
lines joined, the register's lines with the notice, 0.13 s), `/members/` (the table above), `/checks/56/?check=sheet-
signatories&verdict=disagree`, and the files `amendments.csv` (5,966 rows, 17.3 MB, 4.5 s; 5,350 amendments with at
least one person key), `roster.csv` (327 rows), `register_lines.csv` (367) and `ballots.csv` (374, all of legislature
55, which has no roster: their outcome columns are empty); the JSON list of amendments gives `signatories`. 1,054 tests
run on SQLite in memory and pass (38 skipped), 10 of them added after the earlier part of this item;
`makemigrations --check --dry-run` finds no change; `openspec validate add-person-lookup` passed before the change was archived (with warnings that
requirement texts are long), and `openspec validate --all` passes after (30).

After an independent review, the same day: a join of a member key and a register number is now undone when a later
run finds that the names no longer make it (a test renames the register's person, and gives a second person the same
name; the run then ends with an error, after matching, so that a person looks); the privacy statements now say that the register's answers are stored whole and carry fields the site never
reads (walked over the 18 stored answers: on each of 377 lines a language code, N 204, F 144, empty 29, and a
`prestationDate`; no date of birth, address, telephone, e-mail or photograph; no route, release or export of the site hands out a stored copy, by a search of the code for every reader
of the archive and every route); a code block of `docs/API.md` that did
not close was closed, and a test now checks every code block of the Markdown documents. `match_names 56` ran again
on the copy (4.8 seconds; again after the last change, exit 0) and gave the same figures as above, with no join
undone. 1,059 tests pass on SQLite in
memory (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate --all` passes (30).

Not done: no request to `www.dekamer.be`; the register of another legislature was not read; legislature 55 has no
roster; the group on the day of a signature or vote is not shown (`groups_on` is built and tested, no page uses it);
no editor can confirm or correct a match yet; a person holds one join for all legislatures, so two legislatures whose
names disagree about a join would undo and redo it in turn (only legislature 56 has a register now); nothing ran in a container, on PostgreSQL or on a server. After the merge,
on the main database: `read_register 56` (18 requests, about 90 seconds; the snapshot rows made on this copy are not
in the main database), then `match_names 56` after the full fetch of the votes, then `cross_check 56 --check
sheet-signatories`.

2026-12-26, work item 28 merged with the main line after work item 26, on branch `feature/why-it-changed`. The
cross-check migration of this item is now `crosscheck.0004_document_parts`, after the main line's
`0003_sheet_signatories`; on the copy `var/wt/dev2.sqlite3` its recorded row was renamed and the main line's `0003`,
which changes nothing in the database (`sqlmigrate` prints no-op), was recorded as applied, then `migrate` applied
`people.0001`. `deploy_check` now also names the person lookup in its line `Not looked at:`. 1,121 tests run on SQLite
in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate --all` passes 31
of 31. On that copy, with no request to any site: `match_names 56` (5 s) made a roster of 150 persons from the member
keys alone, because the register was never read into this copy, and matched 14,103 of 14,461 signature lines (97.5%);
`cross_check 56 --check document-parts --check sheet-signatories`: document-parts 226 compared, 207 agree, 16 disagree,
3 not comparable (as before the merge); sheet-signatories 804 compared, 669 agree, 13 disagree, 122 not comparable.
Through Django's test client `/d/56K1845/compare/`, `/d/56K1181/amendments/` (88 links to member pages), `/m/07950/`,
`/overview/56/`, `/checks/56/` and `/downloads/` answer 200 with `DISCUSSION_SHOWN` off and on; `/d/56K1845/discussion/`
answers 404 off and 200 on, and the compare page shows 74 lines "Printed under this article number" only when it is on.

2026-12-26, fix item PREP-0 of the cross-check fix plan (rebuild from the archive only), on branch
`fix/archive-only-rebuild`. `import_texts`, `import_amendments` and `import_reports` take `--archive-only`, as
`import_votes` does, and `import_texts` takes `--dry-run`. 1,136 tests pass on SQLite in memory (38 skipped), 15 of them
new in `tests/test_archive_only.py`. Those 15 replace the fetcher with one that fails the test when it is called.
`makemigrations --check --dry-run` finds no change. `openspec validate --all` passes 32 of 32 before the archive and
31 of 31 specs after it.

On the copy `var/wt/fix.sqlite3`, the commands were run one after another with the archive `var/archive`. During
each run the fetcher was replaced by a function that counts its calls and refuses each one:

- `import_amendments 56 --archive-only --dry-run`: 807 sheets listed, 804 up to date, 0 to ask of the site,
  2 without a file, 1 over 8192 kB. The real run with `--archive-only` (5 s) found 804 fresh, 2 without a file,
  1 too large, 0 read again and 0 waiting, and ended without error.
- `import_reports 56 --archive-only --dry-run`: 504 reports listed for 339 dossiers, 501 up to date, 0 to ask,
  3 over 8192 kB. The real run (2 s) found 501 fresh, 3 too large and 0 waiting, and ended without error.
- `import_texts 56 --archive-only --dry-run`, scope `adopted`: 378 dossiers, 1,240 documents current, 34 to obtain,
  0 to be requested, 5 in the archive, 28 over the size limit, 1 without a file.
- The same dry run, scope `main`: 1,905 current, 56 to obtain, 0 to be requested, 5 in the archive, 47 over the
  size limit, 4 without a file.
- The real runs of `import_texts` with `--archive-only` (15 s for `adopted`, 9 s for `main`) read the same 5
  archived PDFs (56K0416001, 56K1215001, 56K1531001, 56K1880001, 56K1914001) and refused them again as unreadable.
  This is not new: they print 645, 682, 613, 664 and 713 pages, over the reader's limit of 600.
  Both runs left 0 documents waiting, and they end with an error because of those 5.

In all eight runs the fetcher was called 0 times. `SourceSnapshot` held 6,260 rows with highest id 6,260 before and
after every run. The runs' logs (3, 3, 1,274 and 56 lines) hold no line with `"requested": true`. Each run's
waiting count equals the "to ask" or "to be requested" count of its dry run, but both are 0 on this copy: the copy
holds nothing that would need a request. A waiting count above 0 is shown only by the tests. The equality holds for
runs without `--limit`. With `--limit`, `import_amendments` and `import_reports` may leave more waiting than the dry
run counts, never fewer: the dry run counts an archived copy against the limit before it is read, and the run does
not count one it cannot read, so it goes further. Two of the 15 tests show this with one unreadable copy and a limit
of 1 (dry run 0 to ask, run 1 waiting).

A first dry run of the scope `adopted` was refused by SQLite ("Expression tree is too large") because one query
prefetched every dossier. The planner now reads one dossier at a time, as the run does.

Not done: no request to any site. Nothing ran on PostgreSQL or in a container.
2026-12-26, cross-check fix item PREP-1 (the verdict "the sources differ", reason classes, one rules file per check),
on branch `fix/sources-differ`, on the copy of the local database `var/wt/fix2.sqlite3` (SQLite), with no request to
any site. Before the change, the unchanged code (`origin/main`, 89b312a) ran `cross_check 56` on that copy: every row
was current (4103 texts, of which 501 had been stored on the copy since its rows were last made and were computed by
that run), and all 14,131 stored rows were saved for comparison. The totals then: version-bounds 1,240 compared, 207
agree, 311 within tolerance, 250 disagree, 472 not comparable; pdf-text 4,103: 2,966, 913, 224, 0; document-facts
4,103: 4,046, 0, 57, 0; page-rules 1,961: 1,914 no rule broken, 47 a rule broken; change-counts 574: 374, 168, 32, 0;
amendment-numbers 804: 762, 0, 42, 0; document-parts 226: 207, 0, 16, 3; sheet-signatories 804: 706, 0, 13, 85;
vote-numbers 158 sittings: 150 agree, 7 disagree, 1 not comparable; vote-totals 158: 92, 0, 66. (The plan's figures
for pdf-text and document-facts, 3,602 each, were made before those 501 texts were stored.) After `migrate`
(`crosscheck.0005_sources_differ`, which only adds a choice: `sqlmigrate` prints no-op), `cross_check 56` computed
every row again, because every digest now holds its check's own rules version (19 minutes 6 seconds, 756 seconds of
it pdf-text; a second run 4.5 seconds, every row already current). The totals are exactly those above, and "the
sources differ 0" for every check (printed then without the colon). The rows not comparable by reason class: version-bounds `pointer` 371,
`pointer-not-stored` 42, `refused-at-store` 2, `not-found` 53, `only-first-way` 4; document-parts `no-bookmarks` 3;
sheet-signatories `no-signature-read` 31, `signature-not-joined` 29, `no-author-listed` 1, `author-not-joined` 2,
`signatures-incomplete` 22; vote-numbers `reader-refused` 1; vote-totals `reader-refused` 1, `no-vote-read` 2,
`no-numbered-vote` 63. A script compared each of the 14,131 units, computed by the new code, with the row stored
before for the same inputs (the old digest rebuilt from the new inputs): all 14,131 have the same verdict, summary,
measure and answers, the same detail but for the added reason class (on exactly the rows not comparable), and a new
digest. Through Django's test client on that copy `/checks/56/`, `/checks/56/?check=document-facts&verdict=conflict`,
`/checks/56/?check=version-bounds&verdict=unanswered` (25 rows, each with its reason in words), `/checks/56/?dossier=56K1550`,
`/sittings/56/`, `/sittings/56/1/` and `/d/56K1550/` answer 200. 1,138 tests run on SQLite in memory and pass (38
skipped); `makemigrations --check --dry-run` finds no change; `openspec validate add-sources-differ-verdict` passes.
Not checked: PostgreSQL (the migration only changes choices, for which Django writes no SQL; CI runs it), a browser,
a container. No row is "the sources differ" yet: the owning items of the fix plan move their rows there. After review, the
same day, on the same branch and copy: a printed source of "the sources differ" must be one of a fixed list
(`crosscheck.outcome.PRINTED_SOURCES`), and readings that differ only in case or spacing count as one; a check is
refused a verdict it cannot have (page-rules, which has one source, is never "the sources differ", so its line has no
such count; the vote checks are never within a tolerance); the words of `no-numbered-vote` now say what the code knows
(the vote reader stored no vote for the sitting), because 2 of its 63 sittings (48 and 50) have a list in the annex;
`/checks/56/` shows the vote checks' rows per reason class and lists their classes; and `cross_check` prints "the
sources differ: N". No rules version changed. `cross_check 56` on the copy then took 4.5 seconds with every row
already current and printed the totals above, with "the sources differ: 0" on every line but page-rules. 1,142 tests run on SQLite in memory and pass (38
skipped); `makemigrations --check --dry-run` finds no change; `openspec validate --all` passes.
2026-12-26, cross-check fix item VOT-1 (the check's own reading of the votes, `vote-count-0.2`), on branch
`fix/vote-counter-independent`, on the copy of the local database `var/wt/fix2.sqlite3` (SQLite) and the stored copies
of the reports in `var/archive`, with no request to any site. Before the change, `origin/main` (6b4091e) printed for
`cross_check 56 --check vote-numbers --check vote-totals`, every row current: vote-numbers 158 sittings, 150 agree, 7
disagree (sittings 12, 22, 48, 50, 60, 81, 96), 1 not comparable (`reader-refused` 1); vote-totals 158: 92 agree, 0
disagree, 66 not comparable. After the change the same command computed all 158 rows of each check again (20 seconds
for both) and printed: vote-numbers 145 agree, 12 disagree, 1 not comparable (`reader-refused` 1); vote-totals 92, 0,
66 (`reader-refused` 1, `no-vote-read` 2, `no-numbered-vote` 63), unchanged. The 12 sittings that disagree: 12 and 22
(an electronic count headed French first, for which the reader read no line in the annex), 48, 49 and 50 (a numbered
quorum count that the reader does not store), 60 (vote 43, annulled: no marker, stated annulled in the body and
headed in the annex; vote 138, whose marker "(Stemming/vote 138 )" the reader did not meet), 96 (vote 1 marked in the quorum form), 117 (vote 61: 1 stored
question, 15 markers, 14 of them "(Vote/stemming 61)"), 127 (vote 1: 93 stored, 94 printed), 81 (no annex, as
before), 92 (votes 1 and 2: headed as electronic counts and stored as votes by name, and stored as carried over
though no question carries a result over) and 110 (votes 1 and 2, quorum not reached: stored as carried over, though
the report prints "Uitslag van de stemming" before each marker and no question carries a result over; the reader
sets that flag on a marker it refuses for having no counts, a fault of the reader left to the items that fix it).
Over the 158 reports the second reading counts 2,162 markers, 703 of them after a question that carries an earlier
result over, 1 vote annulled, and no sign of a vote without a number; the reader stored 2,142 questions, 692 carried
over. 1,177 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change;
`openspec validate fix-vote-counter-independent` passes. Not checked: PostgreSQL (no model or migration changed; CI runs
the tests there), a browser. After review on the same day: a vote stated annulled only by a sentence of the body
("(Stemming nr. 43 is geannuleerd.)", "(Le vote n° 43 est annulé.)") is no gap either, and the series 1 to n is checked
up to 1,000 votes, a higher number being named on its own instead of filling a list with gaps (no report of legislature
56 prints one; the most votes of one sitting stored there is 161). The 316 rows of both checks on the same copy were
marked stale and `cross_check 56 --check vote-numbers --check vote-totals` computed them again in 19 seconds with the
same totals (vote-numbers 145, 12, 1; vote-totals 92, 0, 66); only the summary of sitting 60 changed, which now says
that vote 43 is stated annulled in the body. Then 1,181 tests ran on SQLite in memory and passed (38 skipped),
`makemigrations --check --dry-run` found no change and `openspec validate --all` passed 31 of 31.
2026-12-26, cross-check fix item VOT-3 (the vote reader's grammar of markers and headings, `vote-reader-0.3`), on
branch `fix/votereader-marker-grammar`, on the copy of the local database `var/wt/fix2.sqlite3` (SQLite) and the stored
copies of the reports in `var/archive`, with no request to any site. The reader of `origin/main` (bc548e7) and of the
branch were first run over the 158 stored reports of legislature 56 without writing anything: 1,456 votes, 21 not
read, 58 notes, 2,142 markers, 692 questions carried over before; 1,460 votes (1 annulled), 18 not read, 23 notes,
2,162 markers (the number the second reading counts), 695 carried over after. Only the reports of sittings 12, 22, 48,
49, 50, 60, 92, 96, 102, 110, 117 and 127 read differently. Then `migrate` (the vote's status, migration 0003),
`import_votes 56 --archive-only` (32 seconds, 0 requests: 157 reports read, 1 refused as before (sitting 78), 1,441
votes read, 1 annulled, 18 not read, 2,162 questions, 195,848 ballots, 23 notes), `match_names 56` and `cross_check 56
--check vote-numbers --check vote-totals` (158 rows of each computed again, 16 seconds). Before, as stored: vote-numbers
145 agree, 12 disagree, 1 not comparable (`reader-refused`); vote-totals 92 agree, 0 disagree, 66 not comparable
(`no-numbered-vote` 63, `no-vote-read` 2, `reader-refused` 1). After: vote-numbers 154 agree, 3 disagree, 1 not
comparable; vote-totals 91 agree, 1 disagree, 66 not comparable (`no-numbered-vote` 60, `no-vote-read` 5,
`reader-refused` 1). Agree now: 12 and 22 (count headings printed French first), 48, 49 and 50 (the quorum count is
stored as a count, with the figure of the annex), 96, 117 (vote 61 with 15 questions, 14 carried over), 127, 92 (the
form of votes 1 and 2 is taken from the annex, as the body states none; no longer stored as carried over) and 110 (no
longer carried over). The 3 that disagree: 60 (vote 43, annulled: the reader stores it, the annex heads it, no marker
can number it; the check compares the three lists as they are and does not read the stored status), 81 (no annex,
VOT-2) and 102 (vote 37: 8 markers after "Mag de uitslag van een vorige stemming ook gelden", a phrase the reader does
not take for the carry-over question; before, the flag was set without the question, so the two agreed by chance;
VOT-4). The new vote-totals disagreement is sitting 60 vote 43: the check compares an annulled vote, which has no count
and no ballot, as a vote read; both rows of sitting 60 are a change for the vote checks, not for the reader. s48, s49,
s50 and s110 are `no-vote-read`: their votes print the result only in words that neither reader reads yet (VOT-4). The
fix plan's targets of 9 votes not read and 2 disagreements are not met by this item alone (the 3 quorum counts are now
found and not read). 1,200 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run`
finds no change; `openspec validate fix-votereader-marker-grammar` passes. Through Django's test client on the copy
`/sittings/56/`, `/sittings/56/60/` (vote 43 under "Annulled"; "read: 160 votes read, 1 annulled"), `/sittings/56/48/`,
`/sittings/56/117/`, `/overview/56/` and `/d/56K1379/votes/` answer 200. Not checked: PostgreSQL (one added column with
a default; CI runs the tests there), a browser.
2026-12-26, VOT-3 after review, same branch, copy and archive, no request to any site. Two findings were fixed,
tests first. (1) The reader's own carry-over question now also reads the wording of sitting 102, "Mag de uitslag van
een vorige stemming ook gelden voor deze stemming?" / "Peut-on considérer que le résultat d’un vote précédent est
valable pour celui-ci?" (straight or curly apostrophe): its questions are stored as carried over, as the report prints,
and keep their own question and document number (before, each was taken for a question put to no vote, 16 notes).
Which earlier vote "een vorige" means is not settled here (VOT-4): vote 37 stays not read, now with the reason "vote 37
is not the vote taken just before it". (2) The coverage figure of annulled votes follows the electronic counts, so "Of
those" again follows the votes read. The version stays `vote-reader-0.3`, which no database outside this work copy
holds; the copy's 158 listings were marked as read by an earlier build so that the run read them again. The reader over
the 158 reports, nothing written: 1,460 votes (1 annulled), 18 not read, 7 notes, 2,162 markers, 703 questions carried
over; only sitting 102 reads differently from the first build (notes 16 to 0, vote 37: 8 questions carried over, 9
document references). `import_votes 56 --archive-only` (33 seconds, 0 requests: 157 read, 1 refused (78), 1,441 votes
read, 1 annulled, 18 not read, 2,162 questions, 195,848 ballots, 7 notes), `match_names 56` (6 seconds), `cross_check
56 --check vote-numbers --check vote-totals` (3 seconds; only sitting 102 had changed inputs): vote-numbers 155 agree,
2 disagree (60, 81), 1 not comparable (`reader-refused`); vote-totals 91 agree, 1 disagree (60), 66 not comparable
(`no-numbered-vote` 60, `no-vote-read` 5, `reader-refused` 1). Not fixed here, as it is the check's: sitting 60 vote 43
is stored annulled with no count and no ballot, and `crosscheck/sittings.py` compares it as a vote read; merged alone,
this item turns vote-totals from 92 agree, 0 disagree to 91 and 1 until the vote checks read `RollCall.status` (VOT-2).
The fix plan's target of 26 notes or fewer is met (7); 9 votes not read or fewer is not (18). `coverage 56` prints the
electronic counts (6) right after the votes read (1,441) and the annulled vote (1) after them. 1,201 tests run on
SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate --all`
passes 31 of 31.
2026-12-26, cross-check fix item VOT-4 (questions, results and printed conflicts, `vote-reader-0.4`), on branch
`fix/votereader-questions-conflicts`, on the copy `var/wt/fix2.sqlite3` (SQLite) and the stored copies in
`var/archive`, with no request to any site. Censuses over the 158 stored reports first: 703 carry-over questions (540
"de vorige stemming", 155 "stemming n", 8 "een vorige stemming", each with its French), the green-lights sentence 3
times, the sentence "n leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." 3 times, "Het quorum is niet
bereikt." alone right under a marker once (sitting 49, an electronic count; sittings 48 and 50 print "Het quorum is
bereikt."), other text
between a question and its marker 3 times (each an explanation of vote), and different references in the Dutch and the
French question in 6 questions (sitting 146 vote 26). The reader of the branch and that of `main` (`vote-reader-0.3`)
were run over the 158 reports without writing: 1,460 votes, 2,162 markers and 703 questions carried over in both; not
read 18 before, 0 after; notes 7, 1 (sitting 68, a remark that stands after no vote); names under votes read 195,848,
196,950; document references 2,003, 1,999. Only the reports of sittings 16, 48, 49, 50, 56, 72, 81, 83, 92, 95, 97, 102,
110, 135, 140, 145, 146, 155, 156 and 159 read differently, each for one of the causes the censuses found: 48, 49, 50
and 92 (electronic counts: green lights or a figure in the annex only), 102 vote 37 ("een vorige stemming": the
vote the marker names, taken earlier), 110 votes 1 and 2 and 155 vote 2 (quorum not reached, 65, 71 and 75 took
part; sitting 155 vote 2 was stored before as an ordinary vote) and 49 vote 1 (an electronic count after which the
report states the quorum not reached, with no number who took part printed: no number is stored), 81 votes 1 and 2 (no annex), 140 vote 4 (technical
reasons) and 145 vote 8 (the file ends under 20 abstentions with no name): read without names; 102 vote 38 ("printed
total 36; the counts add up to 136"), 159 votes 20 and 29 (141 and 143 for 145), 135 vote 10, 146 vote 12 and 159 vote
21 (the body prints no and abstentions the other way round from the annex) and 146 vote 26 (one references conflict
over its 6 questions, which keep no document number): kept with both values; 72, 95 and 97 (a question kept across an
explanation of vote: 6 notes fewer); 16, 56, 83, 135 and 156 ("verslag nr. n/m" read in a heading). Then `migrate`
(migration 0004) and the rebuild with the reader as committed after review: the stored reading of the 158 listed
sittings had been made by the first commit of this branch under the same version name, so it was marked as such (the
listings' `reader_version` set for the time of the run to "vote-reader-0.4 (commit 2a0d898)", which the re-reading
replaced: all 158 hold `vote-reader-0.4` again) for `import_votes 56 --archive-only` to read them again (0 requests: 157 reports read, 1 refused as before (sitting 78), 1,459 votes read, 1 annulled, 0 not read,
2,162 questions, 196,950 ballots, 1 note; of the votes read 4 without quorum, 7 with a conflict, 4 without printed
names; 6 questions with a part not read), `match_names 56` (321 names, 196,950 times, all matched) and `cross_check
56 --check vote-numbers --check vote-totals` (158 rows of each computed by the first run of this item, 17 seconds;
after the rebuild all 158 of each were current, since nothing the checks read had changed: they do not read the
status, conflicts or names not printed yet, nor take them into the digest of their inputs (VOT-2)). The 157 reports were then
read again with the committed reader and compared field by field with the stored rows (counts, form, status, reason
not read, names not printed, conflicts, questions, ballots, agreement): 0 differences over 1,460 votes and 196,950
names. A vote is stored as agreeing only where its figures are printed twice and are equal: 1,443 of the 1,460; of the
17 others, 49 vote 1 and 50 vote 1 are counts whose figure only the annex prints. vote-numbers before and after: 155 agree, 2 disagree (60 and 81), 1 not comparable
(`reader-refused`, 78). vote-totals before: 91 agree, 1 disagree (60), 66 not comparable (`no-numbered-vote` 60,
`no-vote-read` 5, `reader-refused` 1); after: 85 agree, 12 disagree, 61 not comparable (`no-numbered-vote` 60,
`reader-refused` 1). Each of the 12 is the check's, not the reader's (fix item VOT-2 changes the check): 48, 49, 50 and
92, the check's second reading prints no figure at the vote for a count printed as green lights or not at all, while
the ballots method and the annex give the figure (76, 75, 76; 53 and 74); 60, the annulled vote 43, as before; 81,
140 and 145, votes whose names the report does not print, compared as if their ballots were missing (0/0/0 against
75/0/1 and 76/0/0, 49/78/17, 84/35/20); 110, votes without quorum whose body prints no block of counts (the ballots
and the annex agree: 0/65/0 and 0/71/0); 135, 146 and 159, the votes whose body and annex print different counts
(126/7/0 and 126/0/7, 104/27/0 and 104/0/27, 81/60/0 and 81/0/60), where both are printed values and the row should
be "the sources differ". The three total conflicts (102 vote 38, 159 votes 20 and 29) agree in vote-totals, as the
check does not compare a printed total. Through Django's test client on the copy `/sittings/56/110/` ("quorum not
reached, 65 took part", no "rejected"), `/sittings/56/49/` ("quorum not reached" without a number who took part),
`/sittings/56/146/` (vote 26: one "The sources differ" paragraph, "printed so in the 6 questions"; its 6 rows of
`/downloads/votes.csv` carry that one conflict), `/d/56K1593/votes/` and `/d/56K1601/votes/` (the votes whose names are
not printed point to no list of names), the member pages of a member with a ballot in sitting 146 vote 26 (no note on
the figures: its only conflict is of document numbers) and in sitting 135 vote 10 (the note), `/sittings/56/159/`, `/sittings/56/81/`,
`/sittings/56/140/`, `/sittings/56/145/`, `/sittings/56/102/`, `/sittings/56/155/`, `/sittings/56/48/`,
`/overview/56/`, `/d/56K1695/votes/`, the votes JSON and `/downloads/votes.csv` answer 200. Not checked: PostgreSQL
(three added columns with defaults and one wider column; CI runs the tests there), a browser. 1,236 tests run on
SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate
fix-votereader-questions-conflicts` passed before archiving, and `openspec validate --all` passes after.

2026-12-26, cross-check fix item PDF-1 (only the letters painted on the page, each once; `pdftext-0.3`), on branch
`fix/pdftext-painted-once`, on the copy of the local database `var/wt/fix.sqlite3`, reading only the snapshot archive.
`cross_check 56 --dossier <code> --check pdf-text` was run on the nine regression dossiers (56K0013, 56K0289, 56K0530,
56K1225, 56K1243, 56K1468, 56K1508, 56K1550, 56K1619; 46 stored texts) before the change: 31 agree, 3 within tolerance,
12 disagree. They were then read again from the archive (`import_texts 56 --archive-only --from N --to N` in both
scopes, `import_amendments` and `import_reports` the same way; no request; all 46 texts are now on `pdftext-0.3`;
13 minutes for the last of three such rebuilds) and checked again: 33 agree, 4 within tolerance, 9 disagree. Per
document: 56K0013001 (colophon drawn three times, 70 letters only in the stored text), 56K0289005 (23) and 56K1508001
(the previous page of a table at x = -519: 30,165 letters and 820 lines) went from disagree to agree; 56K0289001 lost
its 158 doubled letters (24 lines still not one run: within tolerance); 56K0530004 went from 263,517 letters only in
the stored text to 2, and 56K1468001 from 277,244 to 0 (both still disagree on rotated tables, pattern pdf:T2, work
item PDF-2). The second reader (PDFium) now gives letters the stored text no longer holds. Each kind was looked at on
a page rendered by PDFium and is not seen by a reader: 1,258 in each of 56K1243003, 006 and 010 (the clipped lower
part of a pasted annex, among it "Nr. 8 van de heer Van Quickenborne"); 221 in 56K1468001 (white figures on a white
page) and 11 in 56K1550006 (a white "Total pages: 1"; this document goes from agree to within tolerance); in
56K1225001, of its 208, the slide headings drawn twice for a colour gradient ("Highlights Highlights", "ArcelorMittal
in Liège" twice), which PDFium gives twice, but 8 are the "x" PDFium gives for the bullets of a font without a
character map (pattern pdf:T3) and 1 ("d", p. 24) was not looked at. Its 85 letters only in the stored text (1,745
before) are all "(cid:120)", "(cid:131)" and "(cid:137)" written for those bullets on pp. 31 and 35 (pdf:T3, work item
PDF-6). PDFium learns none of these rules here: its side is work item PDF-7. No tolerance row of the nine dossiers
differs only by a doubled header. Amendments: the phantom amendment 8 is gone from the reader on 56K1243006 and 010
(amendment-numbers counts now 16/17/16 and 25/26/25: reader, Dutch headings counted on PDFium's text, French
headings), so the remaining difference is PDFium's. Changes made while measuring: (1) a first rebuild with
pdfplumber's `dedupe_chars(tolerance=1)`, as the plan said, lost 11 letters of a rotated table on 56K1243001 p. 171
that PDFium gives: that function clusters positions transitively; letters are now measured against the letters kept
(`_once`), and 56K1243001 has no letter only in PDFium; (2) after review that distance is also at most half the
letter's width (the two "l" of "ll" in 4 pt type stand 0.9 pt apart; 56K1468001 went from 254 to 221 letters only in
PDFium), and render mode 7 is no longer left out (by the PDF standard its letters become the clipping path and what is
painted next shows through them; the gradient slide headings of 56K1225001 are not drawn in mode 7 but twice and
clipped, and the clip and repeat rules take them). No letter in render mode 3 or 7 was found in the 46 texts, in 56K1923001 or in a random sample of 30 stored texts (405 pages): the rule for mode 3
has no case on real data. A read-only probe of the seven tolerance documents of the diagnosis (56K0230001, 0846001,
0258001, 0832001, 0892001, 0188001, 0279001) gives agree for all seven with the new extractor (2 to 7 doubled header
letters before). Not in the diagnosis: in 56K1923001 an annex (the RIA form, from p. 85) is drawn twice at the same
place, 25,681 letters; the new text holds it once, PDFium gives it twice (probe: the pdf-text figures of that document
would go from 4 and 4 letters to 4 and 21,039, and from 396 to 12 lines not one run). 1,175 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check
--dry-run` finds no change; `openspec validate --all` passes. Not run: the full rebuild of the legislature (checkpoint
CP-1, after PDF-8), PostgreSQL, a browser. On the copy the parts of the main documents of 56K0289, 56K1243, 56K1508,
56K1550 and 56K1619 are gone until `read_discussion 56` runs (a text stored again drops its readings).

2026-12-26, PDF-1 after a second review, same branch and copy. Two rules were corrected in `legislation/pdftext.py`,
each with a test written first that failed before the change: (1) the page box was taken from pdfplumber's
`page.cropbox`, which on a page with /Rotate swaps the axes without turning the box, so with a CropBox off the centre
of the MediaBox visible letters were dropped and cut-off letters kept (at 90 and 180 degrees for a crop on the width,
at 180 and 270 for one on the height; synthetic pages only); the box is now turned by the same matrix as the letters
(and a CropBox that does not overlap the MediaBox shows nothing);
(2) a line stroked in a colour other than white now counts as ground for white letters, segment by segment with half
the line width (a white heading on a 20 pt black bar drawn with `S` was lost), while the inside of a stroked frame
stays white page. The wording on render mode 7 was corrected: it is kept because the PDF standard makes its letters the
clipping path, not because of these documents (no mode-7 letter was found). A read-only probe
(`var/probe/pdf1_review.py`, git-ignored) read all 46 regression texts and 56K1923001 from the archive with the
committed and the corrected extractor: 47 of 47 give the same blocks (46 the same blocks and letters left out; for
56K1243004 a second run compared the two apart: same blocks, 12 letters left out as white on white before, 10 after);
the only change in the letters left out is two
white spaces on p. 227 and 347 of 56K1243004 that lie on a 0.5 pt black column line and are now kept, which changes no
word. The figures above therefore stand and no dossier was rebuilt again. None of the 3,378 pages of those
47 texts has a /Rotate or a CropBox other than its MediaBox (`var/probe/pdf1_rotate.py`). 1,179 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no
change; `openspec validate --all` passes.
2026-12-26, cross-check fix item VOT-2 (comparing the votes of a sitting, `sittings-rules-0.2`, after review `sittings-rules-0.3`, with the second reading
`vote-count-0.3`), on branch `fix/sitting-vote-compare`, on the copy `var/wt/fix2.sqlite3` (SQLite) and the stored copies
in `var/archive`, with no request to any site and nothing read again by the vote reader. Censuses over the 158 stored
reports first, of the lines right after each marker and of the sentence "Dit verslag heeft geen bijlage.": the green
lights 3 times (48, 92 twice), "n leden hebben deelgenomen aan de stemming. Het quorum is niet bereikt." 3 times (110
twice, 155 after a block of counts), "Het quorum is niet bereikt." alone once (49), the sentence that the detail of a
vote is not available once (140 vote 4), and the sentence of no annex in 52 reports, 7 of which print an annex all
the same (2, 48, 49, 50, 111, 144, 147); "the majority is not reached" (95, 3 times) is no
quorum not reached. Then `cross_check 56 --check vote-numbers --check vote-totals` (158 rows of each computed, 15 to
17 seconds; the rows of a first run of this branch were marked stale and computed again after a change of wording, and
a further run found all 316 current). Before, as stored after VOT-4: vote-numbers 155 agree, 2 disagree (60, 81), 1
not comparable; vote-totals 85 agree, 12 disagree, 61 not comparable. After: vote-numbers 157 agree, 0 disagree, 1 not
comparable (78, `reader-refused`): sitting 60 agrees with vote 43 stated annulled in the body and the annex and stored
so, sitting 81 agrees on the reader and the markers, the annex having no answer (the report has no annex). vote-totals
93 agree, 0 disagree, 4 the sources differ, 61 not comparable (`no-numbered-vote` 60, `reader-refused` 1). The four:
102 (vote 38: body 52/84/0 with a total of 36, annex 52/84/0 with 136 names), 135 (vote 10: body 126/7/0, total 133;
annex 126/0/7, 133 names), 146 (vote 12: 104/27/0 against 104/0/27) and 159 (votes 20 and 29: totals 141 and 143 for
counts of 145; vote 21: 81/60/0 against 81/0/60), each figure given alike by the reader's stored value and the second
reading, and each conflict one the reader also stores. Agree now, each compared on what is printed: 48, 92 (green
lights at the vote and the figure in the annex: 76; 53 and 74), 49 and 50 (counts printed in the annex only; 49 with
the status quorum not reached on both sides), 110 (0/65/0 and 0/71/0, 65 and 71 who took part, quorum not reached on
both sides), 140 and 145 (names not printed: counts compared, no ballots), 81 (the counts at the vote only). Not in
this item: sitting 146 vote 26, whose Dutch and French questions print different document numbers; no sitting check
reads document numbers. Through Django's test client on the copy `/sittings/56/159/` (both printed values, with the
paragraph of the reader and the line of the second reading), `/sittings/56/81/` ("2 program methods agree"),
`/sittings/56/60/`, `/sittings/56/110/` and `/checks/56/` (157, 0, 0, 1 and 93, 0, 4, 61) answer 200 and none says
"verified". Not checked: PostgreSQL (no model or migration changed; CI runs the tests there), a browser. 1,255 tests
run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate
fix-sitting-vote-compare` passed before archiving, and `openspec validate --all` passes 31 of 31 after.
After review (`sittings-rules-0.3`): a vote not read is compared only on what the reader kept of it and no longer counts
as a vote compared (a sitting none of whose votes is read is not comparable, `no-vote-read`, unless a figure kept
for one of them differs from the second reading: that is a disagreement, named as a vote not read); the
status "quorum not reached", which the reader stores only for a vote it read, is not compared for a vote not read; and
after a block of counts the reader's stored total is no longer taken for the members who took part (the stored row does
not say whether the report prints that sentence: a figure of the second reading is compared with the total instead).
Then `cross_check 56 --check vote-numbers --check vote-totals` on the same copy, with no request: 158 rows of each
computed again (17 seconds), the same totals (vote-numbers 157 agree, 0 disagree, 1 not comparable; vote-totals 93
agree, 0 disagree, 4 the sources differ: 102, 135, 146, 159; 61 not comparable), a second run 316 current. The copy
holds no vote not read; sitting 155 vote 2 (a block of 74/1/0, total 75, and "75 leden hebben deelgenomen") agrees,
as do 49 and 110. The last wording of a vote not read that differs came after that run and changes no row: the 316 outcomes computed
again in memory from the same copy equal the stored rows. 1,260 tests run on SQLite in memory and pass (38 skipped), 5 of them new for these points; `openspec
validate --all` passes 31 of 31.

2026-12-26, cross-check fix item FCT-1 (the cover date is a fact of its own, `facts-rules-0.3`, cover reader `pdf-cover-0.2`,
text search of the dossier page `page-search-0.1`), on branch `fix/facts-cover-date`, on the copy `var/wt/fix2.sqlite3`
(SQLite) and the stored copies in `var/archive`, with no request to any site. Census first, over the 4,103 document-facts
rows of legislature 56 (the copy holds 501 more texts than the 3,602 of the fix plan's before figures): the number never
differs, the Dutch and French cover dates are the same wherever both are read, and a plain text search of the stored
dossier pages gives the stored filing and distribution dates for all 4,103 documents. Of the 4,099 rows with a filing date
and a cover date, the covers dated before filing lie 1 (9 rows), 2 (3), 5 (3), 10 (1) and 18 days (1) before it, then 89,
151, 255, 365 (2) and 1,096 (2); so every window from 18 to 88 days gives the same verdicts, and the window size decides
17 rows (from 0 to 17 days fewer agree). Split by odd and even dossier numbers, the largest lead is 18 days in the odd half
and 5 in the even half: 21 days covers both, while a window fitted on the even half alone would put two rows of the odd
half outside (56K0855001, 56K1031001). Legislature 55 has no stored document-facts row; computed in memory for its 10
stored texts, all 10 agree on the filing date, which tests no window. Then `cross_check 56 --check document-facts` (4,103
rows computed, 105 seconds; a second run 4,103 current). Before: 4,046 agree, 57 disagree. After: 4,092 agree, 0 disagree,
11 the sources differ, 0 not comparable; no row that agreed before changed. The agreeing rows match the filing date (4,042),
the distribution date (26), a date between the two (3) or 1 to 18 days before filing (17); 4 compare the number only
or the two languages of the cover. The 11 rows whose sources differ: covers 89 to 1,096 days before filing
(56K1236001, whose cover is the page's own distribution date, printed before a filing date mistyped later; 56K1598001; 56K1028001 dated by the conference it reports on; 56K0699002, 56K1055001, 56K1047007, 56K1743001)
and covers after the latest page date (56K1536010 1 day, a report of a second reading whose page prints filing and
distribution on 16 December and whose cover 17 December; 56K0500001 2 days, a replacement reissued; 56K1379004 59 days;
56K1481007 364 days); each shows the page's two dates and the cover's date, each read twice, and nothing is corrected.
Six rows that the diagnosis named as dates mistyped on the dossier page agree under the window, because their cover is the
page's distribution date and the window runs up to it: 56K0322001, 56K0659001, 56K1045001, 56K1268001, 56K1446001,
56K1693001 (their filing dates lie 30 to 1,096 days before distribution); the fix plan's expected 14 to 16 conflicts counted
them. For these six the page rules hold too (their submission date carries the same filing date), so with this item no
check shows their mistyped dates any more; 56K1489004's page prints a distribution date in 2029 for a filing in 2026,
which made its window three years long (its cover is the filing date). The review entry of 2026-12-27 below limits the
window and changes both. Of the 76 covers marked as a replacement, 75 agree and 1 differs (56K0500001). Through Django's test client on the
copy `/checks/56/?check=document-facts&verdict=conflict` lists the 11 rows, each with its table of both printed values,
and none says "verified". The text search's answer is stored with its version (`facts-rules-0.3`; the 0.2 of the first
run above, never merged, did not): `cross_check 56 --check document-facts` again computed the 4,103 rows (259 seconds) with
the same totals, and a second run found 4,103 current. A web search found no published rule of the Chamber saying what
the cover date is: the definition is the owner's (decision Q12). Not checked: PostgreSQL (no model or migration changed;
CI runs the tests there), a browser.
1,299 tests run on SQLite in memory and pass (38 skipped), 17 of them new in `tests/test_facts_dates.py`; `makemigrations
--check --dry-run` finds no change; `openspec validate fix-facts-cover-date` passed before archiving, and `openspec validate
--all` passes 31 of 31 after.

2026-12-27, review of cross-check fix item FCT-1 (`facts-rules-0.4`), on the same branch, copy and stored copies, with no
request to any site. A reviewer found that the window above has no limit after filing, so a filing date mistyped years
early agrees through a cover dated on the distribution date. The window now ends at the later page date but at most 90
days after filing; a cover that says it replaces the document distributed before keeps no such limit, and its row says
so only where the limit would have mattered (before, every replacement row said it was compared with the latest date,
also when its cover matched the filing date). Measured first on the copy: of the 29 ordinary covers dated after filing
and not after the later page date, 21 lie 1 to 18 days after it, then 22 (56K0572004, a report filed 18 December and
distributed 9 January), 30 (56K1693001), 64 (56K1591004, a report of hearings filed 16 July and distributed 18 September),
123, 365, 366, 565 and 1,096 days (56K1045001, 56K1268001, 56K0659001, 56K0322001, 56K1446001, dates the diagnosis found
mistyped on the page). Every limit from 64 to 122 days gives the same verdicts; the limit decides 8 rows. Split by odd and
even dossier numbers, the longest gap kept is 64 days in the odd half and 22 in the even half, and the shortest typo 123
and 365: a limit fitted on the even half alone could be anything from 22 to 364 days, and any value below 64 would put
56K1591004 of the odd half outside; the odd half alone gives 64 to 122, and 90 fits both. Then
`cross_check 56 --check document-facts` (4,103 rows computed, 100 seconds; a second run 4,103 current). Before: 4,092
agree, 11 the sources differ. After: 4,087 agree, 0 disagree, 16 the sources differ, 0 not comparable; the only rows
changed are those five, from agree to the sources differ. The agreeing rows match the filing date (4,042), the
distribution date (21), a date between the two (3) or 1 to 18 days before filing (17); 4 compare the number only or the
two languages of the cover. The 16 rows, by the diagnosis's patterns: a date mistyped on the page (56K0322001,
56K0659001, 56K1045001, 56K1047007, 56K1236001, 56K1268001, 56K1379004, 56K1446001, 56K1743001), a date mistyped on the
cover (56K1055001, 56K1481007, 56K1598001), undecided (56K0699002), dated by the event reported on (56K1028001), a
replacement reissued (56K0500001), and 56K1536010, new since the diagnosis (cover 17 December, page 16 December). The
diagnosis's other undecided row, 56K1693001, agrees: its cover is the page's distribution date, 30 days after filing. Of
the 76 replacement covers 75 agree, none of them past the limit, and 1 differs (56K0500001). Through Django's test client
on the copy `/checks/56/?check=document-facts&verdict=conflict` lists the 16 rows, each with its table of both printed
values, and none says "verified". Not checked: PostgreSQL (no model or migration changed; CI runs the tests there), a
browser. 1,304 tests run on SQLite in memory and pass (38 skipped). In `tests/test_facts_dates.py` 5 tests are new and 2
tightened; before the change 6 of them failed, and the new mirror case (56K1236001, already the sources differ) passed; `makemigrations --check --dry-run` finds no change;
`openspec validate --all` passes 31 of 31.

2026-12-27, cross-check fix item PDF-2 (sideways text read in its own direction; `pdftext-0.4`), on branch
`fix/pdftext-sideways`, on the copy of the local database `var/wt/fix.sqlite3`, reading only the snapshot archive and
asking no site. The thirteen regression dossiers of PDF-2 and PDF-1 (56K0651, 0714, 0530, 0450, 1243, 1921, 0013,
0289, 1225, 1468, 1508, 1550, 1619; 68 stored texts) were read again with `import_texts 56 --archive-only --from N
--to N` in both scopes and `import_amendments` and `import_reports` the same way (27 minutes; 6,260 snapshots before
and after, so no request), then `cross_check 56 --dossier <code> --check pdf-text`. All 68 texts are on `pdftext-0.4`.
pdf-text on those dossiers: 44 agree, 4 within tolerance, 19 disagree and 1 not compared before (56K1921003, stored
after the last check run); 46 agree, 9 within tolerance and 13 disagree after. For the whole legislature on the copy:
2,622 agree, 808 within tolerance, 180 disagree of 3,610. Per document, lines that do not stand as one run in PDFium's
text (several of these texts were still on `pdftext-0.2`, so a read-only probe, `var/probe/pdf2_check.py`, also read
each with `pdftext-0.3`: the effect of PDF-2 alone is the step from 0.3 to 0.4; letter counts are the same in 0.3 and
0.4 for every document): 56K0651001 703 of 894 (0.3: the same) to 5 of 972, now within tolerance (the Dutch and French
of an annex heading read as one line in the turned frame); 56K0651002 567 of 567 and 56K0651004 711 of 761 to 0, now
agree; 56K1243001 19,008 of 35,503 to 62 of 37,797 and 56K1921001 11,011 to 1, both now within tolerance; 56K1468001
2,556 to 126 (within tolerance; its 221 letters only in PDFium are the white figures of PDF-1); 56K0530004 29,346 to
2,208, 56K0714003 25,939 (0.3) to 5,545, 56K0714006 29,654 to 5,571, 56K0714007 2,317 to 99, 56K0714009 29,904 to
1,783, 56K0450001 26,329 to 1,250 and 56K0450003 16,309 to 501 still disagree; 56K1243003, 006 and 010 140, 141 and
138 to 15 each, still disagree on PDF-1's 1,258 clipped letters only in PDFium (PDF-7). No stored line of the 68
texts reads backwards (the check's count; 0.3 gave 542 in 56K0651001 alone). What still disagrees in the turned text
is pattern pdf:T1 of the diagnosis, now visible because the words read the right way: in 56K0714003 all 5,545 lines
lie in turned bands of 2 to 7 columns, cells of a table row joined ("01 01 11.00.01 lim") where PDFium gives the
file's cell order, and in 56K0530004 the 48 lines of one-column turned bands are Dutch and French headings side by
side. That is PDF-3's pattern and was not changed here. A read-only probe (`var/probe/pdf2_backwards.py`) of the other
45 documents the diagnosis found touched by turned text, read by the working tree (so with PDF-1's rules as well,
their stored texts being `pdftext-0.2`): 6 agree, 13 within tolerance, 26 disagree, against 41 disagree and 4 within
tolerance stored; in 44 of them no line matches PDFium's text only backwards, in 56K1058001 one does: on p. 44 a row of numbered check boxes ("1 2 3 4 5 x ...") that PDFium gives in the reverse cell order, a
table and not a reversed word. Of the 49 disagree rows of pattern pdf:T2, 5 become agree and 15 within tolerance (the 14
rows in the rebuilt dossiers measured on the copy, the other 35 by the probe); 29 still disagree, 23 of them on lines (mostly tables
in turned bands, pdf:T1; 56K0496001's residue is upright columns) and 6 on letters only PDFium gives (PDF-1 and
PDF-7). The plan's done line, disagree down 40 to 49, is therefore not reached by this item alone. Not in the
diagnosis, which found every turned page at 90 degrees: 56K1058001 prints two labels upside down (180 degrees),
which are now read the right way ("Sur proposition d'Elia" on p. 81; on p. 39 the Dutch and French labels are drawn
on the same spot and interleave letter by letter, pattern pdf:T7). A first probe also applied the header and
footer margins in the turned frame: 36 table rows of 56K0530004 at the page's side became "running", so turned text
has no header or footer and the repeated titles of turned budget pages (179 in 56K0714006, 007 and 009) are body.
PDF-1 not worse: the four stored blocks of 56K1550001 p. 123 are the same before and after (and it stays within
tolerance, 75 lines); the amendment reader gives the same results on the nine PDF-1 dossiers as PDF-1's rebuild, and
the counts of 56K1243003, 006 and 010 are still 16/17/16 and 25/26/25; amendment-numbers (762 agree, 42 disagree)
and sheet-signatories (706 agree, 13 disagree, 85 not comparable) are unchanged for the legislature. 103 pages
without turned letters (100 drawn at random from stored texts of up to 60 pages, seed 2027, and 56K1550001 p. 123,
56K0651001 p. 7, 56K0530004 p. 5) give the same blocks, field for field, with the 0.3 copy and the working tree
(`var/probe/pdf2_same.py`). The rotation of a block is given by the extractor and not stored. 1,266 tests run on
SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate
fix-pdftext-sideways` passed before the change was archived, and `openspec validate --all` passes after (31). Not
run: the full rebuild (checkpoint CP-1), `match_names`, `find_versions`, `build_change_summary`, `read_discussion` and
the search index on the rebuilt dossiers, PostgreSQL, a browser.
2026-12-27, cross-check fix item VOT-5 (a report dated another day than the list, read when its closing line prints the
listed date), on branch `fix/sitting-report-date`, on a copy of the local database and the stored copies of the
reports, with no request to any site. The vote reader and `vote-reader-0.4` are unchanged; the rule is in
`proceedings/bulkvotes.py`. Sitting 78 of legislature 56 is listed on 28 November 2025 ("vrijdag AM"); its report
prints "Donderdag 27 november 2025" at the top, "De vergadering van donderdag 27 november 2025 wordt hervat om 08.08
uur" and, at the end, "De vergadering wordt gesloten op vrijdag 28 november om 13.42 uur.", with no year. Read over
the 158 stored reports first: 18 print a date in their closing line (14 with "op", 4 without), 17 of them are listed
under the date at their top (sittings closed after midnight: 19, 30, 49, 52, 58, 62, 72, 83, 100, 106, 115, 123, 129,
135, 138, 148 and 151) and only 78 under the date of its closing line; with the new rule, the decision changes for 78
alone. Then `migrate` (migration 0005: 78's listing marked as read under the old date rule), `import_votes 56
--archive-only` (1 second, 0 requests: 1 read, 157 up to date, 0 refused, 0 waiting; the run ends without its error,
since nothing refused or not read is stored for the range any more), `match_names 56` and `cross_check 56 --check
vote-numbers --check vote-totals` (1 row of each computed, 157 current). Sitting 78 is stored under 28 November 2025
with `report_dated` 27 November 2025, part "Voormiddag" and 0 votes; it is the only sitting with a second date.
vote-numbers before: 157 agree, 0 disagree, 1 not comparable (`reader-refused`, 78); after: 158 agree. vote-totals
before: 93 agree, 0 disagree, 61 not comparable (`no-numbered-vote` 60, `reader-refused` 1), 4 the sources differ;
after: 93 agree, 0 disagree, 61 not comparable, all `no-numbered-vote` (78 among them), 4 the sources differ (102,
135, 146, 159). Through Django's test client on the copy `/sittings/56/78/` (200) shows "Plenary sitting 78, 28 November
2025" and "Date printed at the top of the report: 27 November 2025", with the note that the closing line prints the
later day. The rebuild ran before one rule was added after a reading of the diff (a list date earlier than the report's date line is refused); the committed rule, run again over the 158 stored reports, changes no decision. Still refused, by tests with built reports: a list date earlier than the report's date line, a closing line with another day, another weekday or another
year, two closing lines with different dates, a day the month does not have, and the listed date printed only as the
next sitting ("Volgende vergadering vrijdag 28 november 2025"), in a speech, in a closing line without a date or inside
a longer paragraph. Not checked: PostgreSQL (the migration adds a nullable column and updates rows by the ORM; CI runs
the tests there), a browser. 1,314 tests run on SQLite in memory and pass (38 skipped); the 10 tests of
`tests/test_bulkvotes_date.py` are new, and the first 9 of them gave 11 failures and 3 errors before the change (subtests counted); two tests changed on purpose, as the reason of a
refused mismatch now says that no closing line prints a date. `makemigrations --check --dry-run` finds no change.

2026-12-27, VOT-5 after review, same branch, copy and archive, no request. Four changes, each with a test that failed
before it: a closing line that prints no year is read in the year of the report's own date line (the next year when
that would put it before the date line), never the year of the list, so a report dated "Donderdag 27 november 2014"
that closes on "vrijdag 28 november" is refused (28 November 2014 was a Friday too); closing lines are compared by the
date they give, so "vrijdag 28 november" and "vrijdag 28 november 2025" agree; a list date earlier than the date line
now names the closing date the report prints; and a case file that takes over a sitting read in bulk gives it the
date line of its report and clears `report_dated` (same copy or a republished one). A closing year the report prints
is taken as printed, with no bound on the length of a sitting: in the 158 stored reports all 18 dated closing lines
give the day after the date line. Run read-only over the 158 stored reports with the final rule (a script through
`manage.py shell`): 158 taken, 0 refused, only 78 with a second date. `import_votes 56 --archive-only`: 0 requests,
158 fresh, 0 refused, 0 waiting, exit 0; `cross_check 56 --check vote-numbers --check vote-totals`: 158 current;
vote-numbers 158 agree, 0 disagree, 0 not comparable; vote-totals 93 agree, 0 disagree, 61 `no-numbered-vote`, 4 the
sources differ. 1,320 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run` finds no
change.

2026-12-27, cross-check fix item PDF-3 (columns measured against the page's own text, not a fixed 8 pt; tables read
row by row; `pdftext-0.5`), on branch `fix/pdftext-columns`, on the copy of the local database `var/wt/fix.sqlite3`,
reading only the snapshot archive and asking no site. The 24 regression dossiers of PDF-3, PDF-2 and PDF-1 (56K0013,
0191, 0216, 0266, 0289, 0297, 0450, 0530, 0651, 0714, 0853, 1225, 1243, 1468, 1469, 1480, 1508, 1537, 1550, 1619,
1620, 1785, 1847, 1921; 143 stored texts) were read again with `import_texts 56 --archive-only --from N --to N` in both
scopes and `import_amendments` and `import_reports` the same way (23 minutes; 6,260 snapshots before and after, so no
request; 143 texts stored, all on `pdftext-0.5`), then `cross_check 56 --dossier <code> --check pdf-text --check
amendment-numbers` (143 and 53 rows computed). pdf-text on those 143 texts before: 94 agree, 15 within tolerance, 23
disagree, 11 not compared; after: 108 agree, 13 within tolerance, 22 disagree. amendment-numbers: 45 agree and 8
disagree, before and after; the 26 amendment sheets also read in the PDF-2 runs (`var/bulk/56K-amendments-*.jsonl`)
keep their state and counts (214 amendments read). For the whole legislature on the copy after: pdf-text 2,636 agree,
806 within tolerance, 179 disagree of 3,621. Through Django's test client `/d/56K1620/doc/001/` (200) no longer joins
the two languages of p.481 ("Volksgezondheid en van de minister die de" stands alone) and `/checks/56/` (200) shows
those totals.

Per document, stored lines that do not stand as one run in PDFium's text, before and after: 56K1620001 p.481 (the
6 pt gutter) 58 of 58 to 0 of 116, and 16,851 to 14,941 over the document, whose letters differ between the readers
as before; 56K1537001 1,516 of 18,016 to 2 of 19,617 (disagree to within tolerance); 56K1785001 1,694 to 8 (the
same); 56K1480003 37 to 0 (now agree); 56K1243001 62 to 5; 56K1550001 75 to 46; 56K0853007 8,154 of 9,546 to 1,048 of
6,008; 56K1469001 7,113 to 826; 56K0216001 2,390 to 487; 56K0714003 5,545 to 4,767; 56K0714006 5,571 to 5,022.
Worse in the check, each read: 56K0191011 agree to disagree, 402 letters only in PDFium on its cover, which is PDF-1
(the text was still on `pdftext-0.2`; 0.4 and 0.5 give the same 7,571 letters); and documents with tables, now rows
with a tab between their cells, which the check does not split (fix item PDF-7): 56K1468001 126 to 303 (within
tolerance to disagree), 56K0266001 177 to 774, 56K0450001 1,250 to 4,786, 56K0450003 501 to 2,976, 56K0530004 2,208
to 4,890, 56K0714009 1,783 to 5,041, 56K0714007 99 to 405, 56K1243004 358 to 560. Split at tabs, a read-only probe
(`var/probe/pdf3_cmp.py`, `pdftext-0.4` against the working tree) finds 56K1468001 128 lines apart in 0.4 and 17 in
0.5, 56K0266001 181 and 5, fewer in 0.5 on the four worst pages of 56K0450001, 0530004, 0714007, 0714009 and 1243004,
and on those of 56K0450003 7 in 0.4 and 12 in 0.5. Letters and digits are the same in 0.4 and 0.5 for every document
probed (56K1243003, 0651001, 1921001, 1550001, 1468001, 0266001).

Justified prose with rivers does not become columns: two random samples of real pages of legislature 56 (documents
of at most 60 pages; seeds 7 and 11, 302 and 301 pages) read with 0.4 and 0.5: the same words on every page; of the
paragraphs of four lines or more of 0.4, 1,770 of 1,820 and 1,706 of 1,768 are still whole in one block, and every
one that is not was read: abbreviation lists, signature blocks, impact-analysis forms, committee member lists (the
party codes now a column beside the names), tables and slides; lines apart 62 to 59 and 77 to 37, split at tabs 5
and 8. The done line of the fix plan (no merged line) is not reached. The diagnosis of the cross-check listed 2,529
lines joined across a gutter on 401 pages; it was made on texts stored before PDF-1, so they are not all lines that
0.4 joins. A read-only probe (`var/probe/pdf3_joined2.py`, replacing the exact string match of `pdf3_joined.py`)
finds each listed line again among the painted lines of its page and asks whether the two words on each side of the
gutter stand together in one block: 278 are not found and 480 have no space at the listed place; of the 1,771
measured, 0.4 joins 1,696 and the final 0.5 joins 114 and reads 20 more as one table row with a tab between the two
sides. What remains is impact-analysis form lines at the top of a page, slides and diagrams, tables, table titles
and pages with garbled fonts.
Rule (a) of the plan (a gutter is 2.5 word spaces wide) is replaced by aligned column edges with a floor of half an
em, since the 6 pt gutter of 56K1620001 p.481 is narrower than the word spaces of its own lines; the width rule stays
for strips without an aligned edge (OpenSpec change `fix-pdftext-columns`, design). Three rules came from this
verification, each with a test: a line that fills its columns to both edges of the gutter takes it alone (56K1468001
p.25, joined by the first rebuild), a list mark with its sign apart ("002 :", 56K1619009 p.1) and a cell of more than
three words is no figure (56K1178004 p.3); the dossiers were read again after each, the texts on the copy first given
another version so that they would be read, and their check rows computed again. Not run: the full rebuild
(checkpoint CP-1), PostgreSQL, a browser. 1,355 tests run on SQLite in memory and pass (38 skipped); the 28 tests
of `tests/test_pdftext_columns.py` are new, and the first 15 of them were written before the code (11 failed against
0.4, the four guards passed). `makemigrations --check --dry-run` finds no change.

2026-12-27, review of PDF-3, on the same branch and copy, archive only. The figures above are those of the first version
of `pdftext-0.5`; the review changed the reader under the same version, since no text it stored has been merged. What
the review found and what changed, with 13 new tests of `tests/test_pdftext_columns.py` (41 in that file): 8 fail on the
reader before the review, and 5 pass on it, guards of the table's own gutter and of four rules the review broke on its
way and mended, each of which fails without its mending (three rules found while verifying are checked on their real
pages only, no synthetic page reproducing them: a single clear space at an aligned edge in the colophon of 56K1734001
p.2, lines that fill both edges as support for 56K1379001 p.163, and of runs shown alike the first from the left on
56K1550001 p.80): a band takes a gutter of the page only where its own lines show it, so the stretched spaces of a
justified paragraph or heading under a table's gutter are no longer columns (56K1469001 p.114 and p.127, and the vote
sentences of 56K1243008 p.50, whose report gives 154 vote sentences again, 150 in the first version, while 56K1243004
keeps 156); a space shows the gutter when it is at least 2.5 times as wide as the spaces beside it, or 1.5 times beside
an edge the page aligns, or when it is not one of three spaces alike in a row (the heading of a table, whose cells are
set apart by spaces alike, 56K0450003 p.35, 56K0014001 p.85); a drawn rule is evidence beside every line but those whose
space stands out (a coordination of articles whose rule starts under the headings, 56K0289001 p.53); a line cut out of a
band takes the band's gutters where it leaves a space; and a table is read row by row within each language, never across
two (contents in two languages with page numbers over 99, 56K1468001 p.4; footnotes numbered 100 or more; a bilingual
table with a label in each language). The spec text on a short band now says what the code does (a space of two em
inside a column divides it unless the column's line is justified). Read with the final reader, the 24 regression
dossiers again (`import_texts`, `import_amendments` and `import_reports` with `--archive-only --from N --to N`, 25
minutes, 6,260 snapshots before and after, the 143 texts first given another version on the copy so that they would be
read), then `cross_check 56 --dossier <code> --check pdf-text --check amendment-numbers` with the rows of those dossiers
first marked out of date (143 and 53 computed): pdf-text 108 agree, 13 within tolerance, 22 disagree, as with the first
version; amendment-numbers 45 and 8; amendments read 312 and not read 50, as in the first version, and passages under an
article heading 726. Of the 143 texts, 15 have fewer lines apart than with the first version and 3 more: 56K1243003, 006
and 010, one document, 10 to 12 of 1,638. Lines apart, first version to final: 56K1620001 14,941 to 14,802; 56K1469001
826 to 675; 56K0853007 1,048 to 809; 56K0216001 487 to 326; 56K1468001 303 to 191; 56K0714003 4,767 to 4,024; 56K0714006
5,022 to 4,201; 56K0450003 2,976 to 2,883; 56K0530004 4,890 to 4,596; 56K0714009 5,041 to 4,736; 56K1550001 46 and
56K1537001 2, unchanged. Table rows that hold at least three Dutch and three French function words fell from 3,996 to
1,845 in those dossiers; but of those 1,845, 1,229 are now labelled Dutch (30 before) and 266 left undetermined (3,292
before), so most rows that still mix the two languages now carry one language's label. Letters and digits are still the
same in 0.4 and 0.5 for the six documents probed. For the whole legislature on the copy: pdf-text 2,636 agree, 806
within tolerance, 179 disagree; `/d/56K1620/doc/001/` (200) and `/checks/56/` (200) as above. Read-only probes, the
reader before the review against the final one: of the paragraphs of 0.4 still whole in one block, 56K1243008 short
paragraphs (two or three lines) 219 to 223 of 223, 56K1469001 pages 100 to 128 long paragraphs 225 to 237 of 282 and
short ones 95 to 103 of 116; the two samples above give the same counts as before the review; a third sample (seed 23,
200 pages of documents of at most 60 pages) 1,180 to 1,181 of 1,214, and a sample of longer documents (seed 23, 201
pages of documents of 61 pages or more) 1,292 of 1,340 before and after, lines apart 113 to 108, split at tabs 15 to 13.
Lines joined on the measured lines of the done line: 111 before the review, 114 after, with 50 and 20 table rows; newly
joined are a table of figures (56K0444001 p.8), a heading in capitals 3 pt apart (56K0912001 p.10, narrower than the
floor of half an em), two cells of a table (56K0450001 p.31) and a table title in two languages read as part of its
table (56K1469001 p.93); one line is no longer joined (56K0716001 p.27). 1,368 tests run on SQLite in memory and pass
(38 skipped); `makemigrations --check --dry-run` finds no change; `openspec validate --all` passes.

2026-12-27, work item REP-1 (committee reports read in full), on the copy `var/wt/fix2.sqlite3`, from the stored texts
(485 reports in `pdftext-0.2`, 16 in `pdftext-0.4`; none was rebuilt), no request to any site. `read_discussion 56
--no-counts` read the 501 reports with `reports-0.3` in 5 min 4 s; after the code review all 501 were read again from the
same texts (1 min 17 s, the same store function called for each, the reader version unchanged), and `read_discussion 56`
then counted 351 dossiers. Before (`reports-0.2`) and after: read 393 to 469, read in part 61 to 1, no article heading
and no vote 42 to 31, refused 5 to 0; passages under an article heading 10,880 to 11,577; vote sentences 14,746 to
17,844. Of the sentences stored before, four are stored no longer: none prints a vote (56K1325003, 56K1535005, and two of
56K1403005 that say which adopted amendments insert new articles). Seven of 56K1399006 are now stored without the heading
lines that stood glued in front of them, and 39 more, 25 of them in 56K1244007, with a word broken at a line end rejoined
(same votes). No passage is lost; six end earlier, at a heading that is now read. 40 newly stored sentences, drawn with a
fixed seed, were compared with the stored text of their page: none wrong.
The comparison of versions reads whole article numbers only: the 584 passages of 8 reports under numbers with dots are
listed and shown beside no changed paragraph, and the page, the JSON list and the file say so. A vote that names an
article the dotted heading before it does not print is listed under no article. Some dotted headings are still not read, in
one language or both: those of 5 article numbers in 56K0743005 and of 8 in 56K0743008 (a title that wraps, or has a colon
or comma, in a block with other text, or a wrapped "(vroeger art. ...)"), and the French heading of article 9.1.48 in
56K0261003, stored as "Ar t.": what is printed under them stays with the passage before.
Still read in part: 56K1403002, where the minister's replies in the general discussion are printed under article
headings and nothing marks where they end. Of the 31 with nothing to read, 25 are one-page referral reports and 6 have no
part the reader takes as a voting part; one of them, 56K1737004, does print its committee vote, under "II. — ADVIES"
across pages 9 and 10, and it is not read.
Committee votes known not to be read, although their report counts as read (report and page): cut by a block, column or
page, 56K0487005 p10, 56K0662005 p5, 56K0674006 p17, 56K1195007 pp17-18, 56K1235006 p12, 56K1378014 p171,
56K1859007 pp20-21 and, in a report that counts as nothing to read, 56K1737004 p9-10; printed with a word missing, mistyped
or letter-spaced, 56K0514003 p14, 56K0909013 pp142-144, 56K0963029 p431, 56K1378022 p15, 56K1399006 p35, 56K1405012
p251, 56K1683002 p15; a withdrawal said inside a sentence about something else or announced by a speaker, 56K0191006,
56K0300005, 56K0318005, 56K0326007, 56K0551006, 56K0951004, 56K1055003, 56K1501006, 56K1591010; printed in the active
voice ("De commissie heeft het verzoek ... verworpen", mostly requests for hearings or opinions), in about a dozen
reports, among them 56K0913005, 56K0986003, 56K1416003, 56K1518003, 56K1590003, 56K1734002 and 56K1737007. The list
comes from searches of the stored text, not from a reading of every report. A report's approval of its own text is not
taken as a vote. 1,407 tests run on SQLite in memory and pass (38 skipped).

2026-12-28, work item REP-2 (the committee votes still missed), on a copy of that database, from the same stored texts, no
request to any site. `read_discussion 56` read the 501 reports with `reports-0.4`. Before (`reports-0.3`) and after: read
469 to 471, read in part 1 to 0, no article heading and no vote 31 to 30, refused 0; passages under an article heading
11,577 to 11,598; vote sentences 17,844 to 17,972. 135 sentences are stored that were not (all read during the work, by the model and not by the owner);
7 stored before are now stored as part of a longer sentence. New: a sentence cut by the end of a
block is read on; letter-spaced result words and a count without its participle; numbered withdrawals said in other
words; the committee's decisions on requests and positions in the active voice. 56K1403002 is read in full: its replies
article by article stand under "B. Antwoorden van de minister" in the general discussion. 56K1737004, whose vote is cut
across pages 9 and 10, is read.
Still not read, known from searches of the stored text and not from a reading of every report: sentences whose words the
stored text drops or scatters over several blocks (56K0909013 pp142-143); withdrawals that print no amendment number (56K1501006), "all
amendments except ..." (56K1588005) or a withdrawal announced for later (56K0191006); and the headings the stored text
corrupts ("A/rtikel 4" in 56K1403002). A report's approval of its own text is still not taken as a vote.
Filed under the wrong article, from older rules for article headings that this item leaves as they are: two French
withdrawals in 56K1508005 (pp7-8, "(nouveaux)" headings are not read), the withdrawal of an amendment to the title in
56K1368007 (p22, under art. 108: an "Opschrift" / "Intitulé" line ends no passage), and a vote on articles 37 to 54 in
56K0487005 (p9, under art. 54 only). 1,420 tests run on SQLite in memory and pass (38 skipped).

2026-12-28, fix after REP-2 (two heading forms the passage reader missed), on a copy of the local database, from the
same stored texts, no request to any site. `read_discussion 56` with `passages-0.2` (and `reports-0.5`) read all 1,698
main documents and 501 reports again. Before (`passages-0.1`, `reports-0.4`) and after: main documents unchanged
(16,817 passages); reports, passages under an article heading 11,598 to 11,626 (of them listed only 1,764 to 1,774),
vote sentences 17,972 to 17,972, states unchanged. French "(nouveaux)" headings: 28 passages that were not read, in 14
reports. "Opschrift" / "Intitulé" lines: 40 passages in 18 reports now end there. 62 vote sentences are filed
otherwise: 35 that stood under an article stand under none (the title), 15 move from the article before to the new
articles, 12 that stood under none stand under them. Three of the 62 lose a heading that was stored glued in front of
the sentence. Each change was listed and compared by the model, not by the owner. Still not read: "Art. 1er/1 et art.
1er/2 (nouveaux)" (56K1285003 p14, the repeated "art."); the vote on articles 37 to 54 in 56K0487005 p9 is still under
art. 54 only.

2026-12-28, headings that repeat "art." or print "1er" behind a slash, on a copy of the local database, from the same
stored texts, no request to any site. `read_discussion 56` with `passages-0.3` (and `reports-0.6`) read all 1,698 main
documents and 501 reports again. A report heading broken inside its "(vroeger ..." or "(ancien ..." note is now read
over its two lines. Before (`passages-0.2`, `reports-0.5`) and after: main documents, passages under an article heading
16,817 to 16,821 (two in a commentary, shown beside changes; two in an opinion, from a table of articles quoted in it);
reports, 11,626 to 11,677 (51 that were not read; listed only 1,774 to 1,789, so 36 of them may be shown beside a
change); 30 passages end sooner; no passage lost and none changed otherwise; states, notes and the counts per comparison
unchanged. Vote sentences 17,972 to 17,972, 61 filed otherwise: 33 that stood under no article now stand under one, 28
move from the article before to the heading that names them. The new passages are in 8 dossiers. Each change was listed
and compared by the model, not by the owner. Still not read: "Art. 17/2/1", "Art 35 tot 44" (no full stop), "Art. 2 /1",
a corrupt "Art. 131 tot 13 5", a number with its points ("Art. 2, 1° en 2°") and lists of numbers wrapped over two lines
in commentaries (56K1754001, 56K1949001). 1,436 tests run on SQLite in memory and pass (38 skipped).

2026-12-28, the heading forms that were still unread, on two copies of the local database, from the same stored texts,
no request to any site. Now read: a second number behind a slash ("Art. 17/2/1"), "Art" without its full stop, a space
before the slash ("Art. 2 /1"), a list of numbers over two lines, the points of an article taken by turns ("Art. 2, 1°
en 2°", "Art. 4, a)", "Art. 3.1°"), and a note on the article of another act ("Art. 7 (artikel 197 van het koninklijk
besluit)"). `read_discussion 56` with `passages-0.4` (and `reports-0.7`) read all 1,698 main documents and 501 reports
again. Before (`passages-0.3`, `reports-0.6`) and after: main documents, passages under an article heading 16,821 to
16,908 (87 that were not read; 73 of them may be shown beside a change), two documents from "none" to "read"; reports,
11,677 to 11,686 (9; 4 of them may be shown); 31 passages end sooner; no passage lost and none changed otherwise;
sections unchanged. Vote sentences 17,972 to 17,972, 11 move from the article before to the heading that names them.
Reworded or removed paragraphs with a passage beside them: Dutch 8,777 to 8,789 of 10,496, French 8,479 to 8,495 of
10,205. The new passages are in 21 dossiers; each has its twin in the other language. Listed and compared by the model,
not by the owner. Left unread on purpose: headings with "§" and "Artikel 1:", which where met number the articles of an
agreement or of another act. Still not read: a corrupt "Art. 131 tot 13 5" (56K0569003); "Art. 3.2" meaning article 3,
point 2 (56K1244001 p15, so its text stands under "Art. 3.1°"); "Artikel 310 (lees: 10)". 1,478 tests run on SQLite in
memory and pass (38 skipped).

2026-12-28, cross-check fix item PDF-4 (lines and paragraphs from the height of the letters; `pdftext-0.6`), on branch
`fix/pdftext-lines` with `main` merged in, on copies of the local database, reading only the snapshot archive. 31 dossiers, the regression dossiers of this item and of the three PDF items before it
(56K0013, 0191, 0216, 0266, 0289, 0297, 0450, 0530, 0610, 0651, 0714, 0853, 0963, 1127, 1225, 1243, 1468, 1469, 1480,
1508, 1537, 1538, 1550, 1619, 1620, 1754, 1766, 1785, 1847, 1859, 1921; 229 stored texts), were read once with the
code of `main` (`pdftext-0.5`, `stagefinder-0.2`) and once with this branch, on two copies, by the same commands:
`import_texts` (both scopes), `import_reports` and `import_amendments`, each with `--archive-only --from N --to N`,
then `match_names 56`, `read_discussion 56`, `find_versions 56`, `build_change_summary 56` and `cross_check 56
--dossier <code>`. A script ran them and gave the import commands each reader's `extract_blocks` output from a cache;
for four documents the stored blocks were compared with a fresh reading and are the same. After pull requests #40 and
#41 were merged in, `read_discussion 56` was run again on both copies (`reports-0.6`, `passages-0.3`); the passage and
vote-sentence figures below are from that run.

pdf-text on the 229 texts: 166 agree, 31 within tolerance, 32 disagree before; 169, 32 and 28 after. No row has a
worse verdict; 56K0963004, 56K0963019 and 56K1127009 now agree, 56K0963020 and 56K1127012 are within tolerance.
14 rows have more stored lines that do not stand as one run in PDFium's text, 16 have fewer. In most of the 14 it is
that more table rows are now one line with a tab between their cells, which the check does not split (fix item PDF-7).
Split at tabs, a read-only probe finds, before and after: 56K0530004 474 and 447, 56K0714003 431 and 387, 56K0714006
420 and 375, 56K0714009 421 and 378, 56K0853007 0 and 0, 56K0963030 38 and 6, 56K0216001 53 and 52, 56K0216003 54 and
53, 56K0963001 6,474 and 6,382 (94 and 14 without the lines of fonts that give no letters), 56K1550001 46 and 40; in
56K1619001 and 56K1620001 (one file) the added lines are such font codes (8 and 4 lines apart without them). Two rows
rise also when split: 56K1754001 27 to 34 (on pp.86-95 a raised footnote number is now in its line of text or note,
and PDFium gives the number a line of its own; on pp.70 and 83 the answer "Pas d'impact" of a form is now in one line
with the label "T19." beside it) and 56K1243004 22 to 27 (a value and a label of a chart set side by side are one
line). In 56K1468001 the check now counts one stored line as read backwards.

The dating line ("Gegeven te Brussel", "Donné à Bruxelles"): in the texts of the regression dossiers 49 blocks hold
one; 26 began with other text before, none after. A read-only probe of every page with a stored block that holds one
(226 pages of 216 files, 447 blocks), read with both readers: 261 blocks began with other text with 0.5 (in 150
files), none with 0.6; text follows the date in its block 53 times before and 3 times after (twice a signature on
56K1001001 p.31, set less than an empty line below; once a comma, 56K1314001 p.39). In the stored texts 56K0963020
pp.9-13 and 56K1127009 hold "CO2" 33 and 15 times (never with 0.5), and lines that are a number alone fell from 42 to
6 and from 17 to 1; on 56K1754001 pp.88-95 they went from 48 to 50 (footnote numbers in a column of their own, with
digits 0.1 pt high). Pages of footnotes set close under a full last line (56K0885001 p.7, 56K0791001 p.5, 56K0733001
p.4, 56K1046001 p.10, 56K1842001, 56K0208001, read by the probe only) keep the body in one block and the notes apart.

Downstream on the same dossiers: amendments read 579 and not read 76 before, 581 and 74 after; vote sentences 2,470
and 2,470; passages under an article heading 3,748 and 3,808, all 60 more from the commentary on the articles of
56K1127001 (pp.4-18), which 0.5 did not read at all. amendment-numbers: 79 agree and 10 disagree both times.
sheet-signatories: 67 agree, 1 disagrees, 21 not comparable before; 69, 1 and 19 after. change-counts,
document-facts, document-parts and page-rules: the same verdict counts. A detected version holds the same words as
before, but that the dating line is no longer inside it (nor, on 56K1127001, 56K1538001 and 56K1550001, the King's
formula or signatures), "CO 2" reads "CO2", and 56K0216003 now has one. version-bounds: 10 agree, 23 within
tolerance, 18 disagree, 46 not comparable before; 7, 27, 18 and 45 after. Headings and the closing formula are now
blocks of their own, so the ways start or end some blocks apart: 56K1243001, 56K1620003 and 56K1754001 go from agree
to within tolerance (the run of numbered articles starts at "Artikel 1", 4 blocks after the chapter heading);
56K1766001 goes from within tolerance to disagree (the wording shared with another document ends before "Kondigen
deze wet af" and "Promulguons la présente loi", which are now 2 blocks of their own that the finder takes in).

The general accounts bill 56K0216 had no version of its document 003 with 0.5: more than half of the blocks of the
range had no determinable language, the finder's limit. Split finer, that share fell to 0.48, so the version would
have taken in the annex tables (a measure by lines or characters would not have helped: 0.26 and 0.09 with 0.5). The
finder (`stagefinder-0.3`) now ends a version at a heading "TABELLEN" or "TABLEAUX" alone in its block: d003 ends on
p.5, and `/d/56K0216/compare/` holds none of the tables. Its version-bounds row disagrees, since the two other ways
of the check do not know the heading and run on to p.35. The rule also gives the other accounts bill with such a
heading that had no version, 56K1736003 (outside the set, stored with an older reader), one that ends on p.5 before its
tables. Through Django's test client `/d/56K1550/doc/001/` (200)
shows "Gegeven te Brussel, 18 mei 2026" on its own, `/d/56K0963/doc/020/` (200) holds "CO2" 33 times and `/checks/56/`
answers 200.

Outside the regression set, 300 documents drawn by a seeded sample (texts of up to 307 pages), read by the probe
only: body blocks that start with a lower-case letter 9,356 with 0.5 and 8,681 with 0.6; lines apart, split at tabs,
2,751 and 2,745; blocks with the dating line that began with other text 18 of 26 and none.

Not reached and not run: the fix plan's targets for pdf-text are for the whole legislature (tolerance down 60 to 150,
disagree down 5 to 10) and are unverified until the full rebuild (checkpoint CP-1); no request to the Chamber; not run
on PostgreSQL or in a browser. Known limits of this reader:
- A block can end inside a sentence where 0.5 kept it: the probe finds 107 such places in 17 of the regression
  documents and 24 in 6 of the sampled ones. Most are labels of rows in budget tables printed sideways, where a row
  that crosses a column is cut out and the label's second line falls in the next band (56K0530004, 56K0714003,
  56K0714006, 56K0714007, 56K0714009); on forms that set answers in 8.5 pt, 14 pt apart, beside labels set closer,
  each answer line is a block (56K1127001 p.31, 56K0963001 p.276); a numbered item of a contents page is cut after
  its first line (56K0195004 p.38).
- On 56K1379001 p.173 lines of the two columns of a table of articles are read by turns: once the page is cut into two
  bands at its blank line, word ends that line up by chance are taken for a second gutter. 0.5 read the page right.
  A count over the regression and sampled documents finds 6 blocks (6 pages) where 0.6 takes lines of two blocks of
  0.5 by turns, the other five in table cells, and 35 blocks (34 pages) where 0.5 did so with two blocks of 0.6.
- A paragraph set apart by less than an empty line after a justified last line runs on into the next; headings of a
  budget table can be read across their columns (56K0530004 p.251); two rows of a list or table set less than two
  type heights apart can share a paragraph.
- Ragged text set double on a page whose header reaches further right than its lines is split line by line (seen on a
  page made for the test, not in a document).
- 56K1038003, an accounts bill whose annex opens with no heading the finder knows, would get a version that runs into
  its tables when it is read again, with 0.5 (41% of blocks without a language) as with 0.6 (35%).

1,469 tests run on SQLite in memory and pass (38 skipped), 33 of them new on this branch (31 in
`tests/test_pdftext_lines.py`, 2 in `tests/test_stagefinder.py`); one test of PDF-3 in `tests/test_pdftext_columns.py`
now sets its two columns 20 pt from line to line instead of 14, since justified lines closer than two type heights are
one paragraph. `openspec validate` passes.

2026-12-28, cross-check fix item PDF-5 (the text a PDF declares for its glyphs, /ActualText; `pdftext-0.7`), on branch
`fix/pdftext-actualtext`, on copies of the local database, reading only the snapshot archive, no request to any site.
The 31 regression dossiers of PDF-4 (229 stored texts) were read with the reader of `main` (`pdftext-0.6`) and with
this branch's, on two copies of one database, by the same commands as for PDF-4. That run used the branch's reader
before its last two refusal rules; the branch's reader as first committed then read the same 229 documents, and 300
others drawn by a seeded sample, and gave the same pages, blocks and warnings for all 529. After the code review the
reader changed again (glyphs the font maps to no character, a UTF-16LE string, an operator without its operand, one of
two drawings declared, signs dropped with fewer characters, Hangul fillers, the cost of long sequences): it gives the
same pages, blocks and number of warnings for the 529, and its replacement rules give the same refusals and glyph
texts as the earlier ones on every sequence of the survey below (no sequence holds a glyph without a character), so the
figures stand.

The declarations: a read-only survey of the 4,103 stored PDFs of legislature 56 finds 994,373 sequences with
/ActualText, all tagged Span, their lists inline, in UTF-16BE, none across lines, 886 with no glyph, 16,230 inside a
form. The committed rules, replayed on the survey with every glyph taken as painted, refuse 6: two declare U+FFFD over
dot leaders (56K1619001, 56K1620001) and four a space over a glyph that reads " ." (56K0449001); those glyphs keep
their own text.

pdf-text on the 229 texts: 169 agree, 32 within tolerance, 28 disagree before; 189, 12 and 28 after. No row has a
worse verdict; the 20 that changed went from within tolerance to agree. 29 rows have fewer stored lines that do not
stand as one run in PDFium's text, none has more. A probe counts the stored lines that are not in PDFium's page text
as they stand but are once the accents are taken off both: 66 before, 12 after. The 12 are four distinct cells of
tables, repeated; on one page for each, PDFium's text holds the accented words too (the probe matched a word without
the accent beside them, such as the Dutch "Laïciteit" for the French "Laïcité").

The named cases, read from the archive and seen on their text pages through Django's test client: 56K0530004 p.5
"financi-" / "ële", 56K0610005 p.5 "be-" / "ëindiging" (the same in 56K1859001 p.157), 56K1766005 pp.15 and 23 "co-" /
"ördinatiecel"; all four had lost the trema.

What changed in the text: no document has other blocks, lines, columns or languages. In the 229 texts, 227 differ, by
7,754 changes of characters: 4,386 of case (small capitals), 2,451 spaces no longer stored, 436 spaces that are a dot,
389 non-breaking hyphens declared as "-", 37 dots added, 54 letters with a trema (34 "ë", 11 "ï", 9 "ö") and one
hyphen in an address. The spaces no longer stored are glyphs the layout program draws where a line may break: 1,723 of
them had a letter on both sides, mostly in the middle of a word ("éten dues" is now "étendues"), the others stood in
addresses and before the dots of contents pages. In the 300 sampled: 299 differ, 10,277 changes (6,256 spaces, nearly
all in web addresses, 2,997 case, 725 hyphens, 258 spaces that are a dot, 30 trema letters, 8 accents composed, 3
others). PDFium holds the two sides of a removed space joined at 1,987 places of the 229 texts and 4,577 of the sample
and spaced at none; 458 and 1,627 stand at a dot or a line end, and for 9 and 52 the probe found neither form. The
breakdowns of the removed spaces come from separate probes, which align the two texts block by block and count 2,454
in the 229 texts, not 2,451.

Downstream on the 31 dossiers: amendments read 581 and not read 74, vote sentences 2,470 and passages under an article
heading 3,808, the same before and after; so are the verdicts of amendment-numbers, sheet-signatories, document-facts,
document-parts, page-rules and version-bounds and the 78 detected versions. Of 10,370 stored parts of amendments, 14
differ, two by more than case, spaces, dots and kind of hyphen ("financiële" in a justification, 56K0963028 and
56K0963031). Three of the 44 paragraph comparisons count differently. In 56K0610 headings in small capitals now match
(French: 383 to 388 paragraphs unchanged, 108 to 106 reworded; Dutch: 385 to 390 unchanged); in 56K1859 (Dutch, 291 to
292 unchanged) a paragraph matches whose word, broken at a line end, had lost its trema. change-counts goes from 23
agree and 13 within tolerance to 24 and 12.

Not reached and not run: the fix plan's target for pdf-text is for the whole legislature (within tolerance down 50 to
120) and is unverified until the full rebuild (checkpoint CP-1); not run on PostgreSQL (no schema or query changes) or
in a browser; the partly painted sequences of the documents outside the 529 were not looked for. Known limits:
- /ActualText of structure elements (tagged PDF) is not read; the bytes of 8 of the 4,103 files name a structure tree.
- A declared text of a sequence with no glyph has no place and stores nothing (886 sequences).
- When the declared text holds another number of characters than the sequence has glyphs, which glyph stood for which
  is not known; there only the rules on showing something, on keeping half the letters and on signs protect the glyphs'
  text. A sign is missed only where fewer visible characters remain: one replaced by as many letters is taken as the
  file says.
- A glyph that the font maps to no character takes declared letters; a space or a control character declared over it is
  refused, and pdfminer's "(cid:N)" stays.
- Each of several nested sequences is applied to all the glyphs inside it, so the work grows with depth times glyphs.
- Of two nested sequences the reader takes the outer one and PDFium the inner one; no file of legislature 56 nests them.

1,509 tests run on SQLite in memory and pass (38 skipped), 40 of them new (`tests/test_pdftext_actualtext.py`).
`makemigrations --check --dry-run`: no changes. `openspec validate` passes.

2026-12-29, commentaries on an agreement's articles (`basis-0.3`), on two copies of the local database, from the same
stored texts, no request to any site. Of the 591 commentaries that had the bill's numbering, 11 are about the articles
of an agreement the bill approves; nine of them hold passages. `read_discussion 56` read all 1,698 main documents and 501
reports before (`basis-0.2`, `main` with `passages-0.4` and `reports-0.7`) and after: 10 commentaries (400 passages) move
to "not established" (56K0619001, 1000001, 1130001, 1207001, 1319001, 1320001, 1618001, 1636001, 1702001, 1822001);
commentary passages with the bill's numbering 12,618 to 12,218, listed only 1,918 to 2,318; passages, vote sentences and
reports unchanged. Reworded or removed paragraphs with a passage beside them: Dutch 8,789 to 8,789 of 10,496, French
8,495 to 8,494 of 10,205 (one paragraph of 56K0619; in the other dossiers a committee report's passage stands beside the
paragraph too, or no paragraph had one). The eleventh, 56K1486001, holds no passage (its headings "Artikel 1:" are not
read) and keeps the numbering `document`. 56K1618001 is listed only as a whole, including its four passages on the bill's
own articles. Classified by the model from the printed text, not by the owner. 1,527 tests run on SQLite in memory and
pass (38 skipped).

2026-12-29, cross-check fix item PDF-6 (fonts that give no letters; `pdftext-0.8`), on branch `fix/pdftext-not-text`,
on copies of the local database, reading only the snapshot archive, no request to any site.
The 31 regression dossiers of PDF-4 and 56K1328, 1775 and 1778 (235 stored texts) were read with the reader of `main`
(`pdftext-0.7`) and with this branch's, on two copies of one database, then `match_names`, `read_discussion`,
`find_versions`, `build_change_summary` and `cross_check` as for PDF-4. The figures are those of the second run, made
after the review fixes below and after `main` with the `basis-0.3` change was merged in; its import commands took each
file's blocks from a cache that the same working tree's reader had filled, several files at once.

Stored blocks of the 235 texts that hold "(cid:": 33,555 before, 0 after. After: 24,856 blocks "not-text", 8,749 other
blocks with a gap marked "�" (328,862 blocks before, 330,686 after). Unchanged, per document: amendments read (581)
and not read (74), vote sentences (2,476), passages (3,826), parts of main documents (303), the versions found, and the
change counts (706 rows of 353 dossiers, none "not counted" before or after). No stored passage and none of the 81
versions of the 34 dossiers holds an unread part: what could not be read lies in annexes, such as impact-analysis forms. Every check has
the same verdicts before and after (pdf-text 192 agree, 12 within tolerance, 31 disagree). Stored lines that do not
stand as one run in PDFium's text: 68,556 before, 29,950 after; 9 pdf-text rows have fewer (56K0963001 6,591 to 223,
56K1619001 15,172 to 6, 56K1778001 688 to 1), none has more.

All stored PDFs: a read-only survey of the 4,103 stored PDFs of legislature 56 finds glyphs without a character in
66 (mostly Calibri and Source Sans Pro, then Cambria). The branch's reader read those 66 and 26 more that hold
private-use characters (92 files, 10,793 pages): no block holds "(cid:", and the 33,766 "not-text" blocks, in 50 of the
files, all name their fonts. The other 16 files with such glyphs hold only blank glyphs, now spaces, or symbols known
by their outline.

The check's side (PDF-7, branch `fix/pdfwords-check-side`, not merged) was tried against this reader in an ignored copy
of the tree (its tests again after the review fixes, with the same outcome; the four cases below are of the first run, and
no stored block, box or role differs since). Its test that waits for this item passes. Four of its other tests fail there (11 failures, one test with
8 cases), because they look for "(cid:" in the stored text: its two area tests pass when they select the blocks by
role, and two tests of its rule need what the reader before this item stored. They need that change when that branch
is brought up to date. pdf-text with its rules, read-only, on the main documents of the regression cases:
56K1778001 agrees (31,103 glyphs in not-text areas, none of them readable); 56K1619001 disagrees, with the same letters
and 4 lines apart, as before this item; 56K1328001 disagrees by 16 "letters" PDFium gives as U+067A from the glyph
numbers of Calibri bullets inside areas (before: the same 16 as letters only in the second reading); 56K1775001
disagrees with the same figures before and after (its bullets are stored as "→", ordinary text).

The pages, through Django's test client on the work copy: the document page, XML, comparison and dossier page of the
coded texts answer and hold no font code. A form page of an impact analysis shows many notices: 56K1619001 has 11,032
areas and 7,601 notices on 323 pages, because lines that hold only a mark ("☐ �") stand between them. The reader as
first committed took
about 5% more processor time on a text without such fonts (111 pages, 69 s against 66 s) and 21% more on a coded one
(461 pages, 313 s against 259 s).

Review fixes of the same day. A not-text block now takes the language of its column: of the 24,856 areas 2,376 are
French, 322 Dutch and 22,158 have no determined language; no stored block, box or count differs otherwise. An area in a
page's top or bottom margin is flagged (migration 0012) and is no missing passage: none in the 235 texts, 41 in 3 of
the 92 files (56K1368001, 56K1526001, 56K0866001). `TextStage.unread()` ran one query per block of a document:
56K0963's comparison page went from 15,760 queries and 10.3 s to 19 and 2.5 s, its text versions in the JSON
interface from 18,668 and 10.3 s to 22 and 1.2 s (both through Django's test client on the work copy, the first
committed method put back at run time for the figures before). The paragraph download marks
an area of a margin in a column `page_margin`. A file needs 20 characters
of text and glyphs without letters outside the margins to count as having a text layer (none of the 92 files is
refused). Beside an unread passage the counts of a comparison and the detail of a change say they are of what could be
read. The look-back that gives following areas one notice took time with the square of a page's areas, 65 s to render
56K1619001's page at import; along siblings it takes 0.7 s, and the notices of the 7 coded documents of the work copy
are those a walk in reading order gives.

Known limits:
- Calibri, Cambria and Source Sans Pro passages stay unread; no glyph table is guessed and no optical character
  recognition is used.
- An area without a determined language (a column of which nothing can be read, a band across the page) counts for
  every language: a gap in it is said of each version and passage that covers it.
- Text of the document that stood in a page's top or bottom margin would be left out, as readable text there is.
- A font whose table gives private-use characters is stored as before: 56K1641001 is a form wholly in such characters
  (3,869 blocks).
- An article heading in a font without letters is not found: the passage under the heading before runs on to the next
  readable heading. A passage does not take in an unread area after its last block unless that block has a gap.
- Only TrueType programs of CID fonts are read for outlines; Wingdings 2 and 3 and Webdings are not mapped.
- Texts stored earlier keep their codes until they are read again (6,623 blocks of the work copy, all `pdftext-0.2`).
- Until PDF-7 is merged, the pdf-text check counts the letters of the reason as stored text on the pages concerned.
- Not run on PostgreSQL (two migrations: a new choice of `TextBlock.role` and the column `margin`) or in a browser.

1,579 tests run on SQLite in memory and pass (38 skipped), 52 of them new in `tests/test_pdftext_nottext.py` and
`tests/test_not_text.py`. `makemigrations --check --dry-run`: no changes. `openspec validate` passes.

2026-12-27, cross-check fix item PDF-7 (the check's side of the text read from a PDF: `pdfium-text-0.2`,
`text-rules-0.2`, `heading-count-0.2`), on branch `fix/pdfwords-check-side`, on the copy of the local database
`var/wt/fix2.sqlite3`, reading only the snapshot archive and asking no site. Built, not merged: it waits for PDF-6,
whose blocks of kind `not-text` it reads (its end-to-end test is tagged `waits-for-pdf6` and skipped until then). The
25 regression dossiers of PDF-1, PDF-2 and PDF-7 (56K1243, 0714, 0912, 1244, 1778, 1821, 0659, 1923, 1225, 0013, 0289,
0450, 0530, 0651, 1468, 1508, 1550, 1619, 1921, 1460, 0427, 0502, 1386, 1626, 1058) were first read again with
`import_texts 56 --archive-only --from N --to N` in both scopes, `import_amendments` and `import_reports` the same way,
so every text is on `pdftext-0.4`; then `cross_check 56 --dossier <code> --check pdf-text --check amendment-numbers`
with the check of main and with this branch (to make the branch's rows be computed again between runs, their stored
digest was marked out of date on the copy; derived rows only). pdf-text on those 110 documents: 70 agree, 17 within
tolerance, 23 disagree before; 74 agree, 0 within tolerance, 36 disagree after (no tolerance is left). amendment-numbers
on their 36 sheets: 26 agree, 10 disagree before; 33 and 3 after: the 4 sheets where PDFium's hyphen mark hid a heading
(56K0714010, 0912008, 1244006, 1244009) and the 3 with the phantom amendment 8 in the second count (56K1243003, 006,
010) agree; 56K0502004, 1244003 and 1550002 disagree as before. What the second reading left out on the 110
documents: 607,577 letters outside the page, 14,417 not painted (clipped or near white, decided by rendering the page
with and without them), 23,494 copies drawn on the same spot, and 610,499 glyphs that have no letter (coded fonts).
Per document: 56K1243003, 006 and 010 from 1,258 letters only in PDFium to 7 (1,343 not painted, the clipped annex);
56K1923001 from 21,039 to 4 (21,956 copies: the annex drawn twice); 56K1468001 from 221 to 0 (the white figures);
56K1550006 from 11 to 0, now agree; 56K1460001 from 4,375 to 0 and 56K0502004 from 248 to 0, now agree; 56K1778001
from 184,113 and 25,412 letters to 0, now agree (16 coded pages: 740 stored lines with font codes and 31,525 glyphs
without a letter, left out of both counts); 56K1619001 from 3,453,190 and 486,021 letters to 0 (323 coded pages), still
disagree on 3,966 table lines. No row is not comparable: every document with two text layers also differs otherwise.
Three rules were added after a first run, each from a pattern of the run and with a test that failed before it:
the letters PDFium gives for one glyph ("ﬀ" as two f with one box) were taken for copies and for layers (200 letters of
56K1921001, 414 of 56K1626001); an italic "ij" or "lij" set tight was taken for two layers (spots on 4 agree rows); and
a copy needs an overlap of 80 % of the smaller box, since the second text layer of 56K1821001, drawn 1.3 to 2 pt off,
overlaps by 0.53 to 0.73 and is no copy (copies measure 0.97 to 1). A layer is now two letters whose boxes overlap by a
tenth of the smaller box (the page number drawn half over the footer of 56K0659001 p. 32, which the first rule missed);
on every page of 44 documents of agree and tolerance rows no two such letters overlap at all, and no agree row of the
110 has a spot. The 36 rows that disagree, page by page (a read-only probe of the copy): on 1,799 pages of 29 rows only
lines differ, no letter (columns and tables, PDF-3); on 36 pages of 16 rows a Dutch word split at a line end where the
trema falls ("ge-" and "informeerd") carries its declared letter ("ï") in the file, which PDFium gives and the first way
does not yet store (ActualText, PDF-5, seen in the file on 56K1923001 p. 43; 76 letters; it is the only difference of 56K1244009, 1619003, 1921001 and
1921003); on 41 pages of 8 rows the stored text keeps letters the second reading finds not painted or drawn twice
(1,447 letters: 56K1821001 stores its Dutch text twice, the copies within 1 pt, "AAddvviieess", and a French text
under a white box, counted as 477 layered lines; 56K1225001 a hidden line interleaved with the heading "The roadmap:";
56K1386001 "Variamax." where the page shows "Varia"; 56K1626001); on 3 pages of 3 rows one embedded font gives raised characters differently ("1ᵉʳ" stored as "1⁶⁶",
"145²⁶" read by PDFium as "145²"; 10 letters; PDF-4 and PDF-6); and on 79 pages of 9 rows single letters differ that
were not named one by one (one letter a page in the budget tables of 56K0714003, 006 and 009 and 56K0530004,
the "3e" and "56e" of the header of 56K1243003, 006 and 010 p. 10, the subscript of "CO₂" in 56K0427001). These are
the residuals a share used to hide; none is set as a tolerance here, as the plan leaves that to checkpoint CP-1.
`COVER_PAGES` stays 2: in 70 documents drawn at random (seed 2027) 94 of the 5,355 body lines of pages 1 and 2 still
do not stand as one run, in 41 documents, nearly all on the table of abbreviations. Old against new second reading on
93 pages drawn at random from 50 documents whose row agreed (seed 2027): the same letters on every page, no spot. The
second reading takes about 0.05 s a page (398 s for the 7,891 pages of the 110 documents; 56K1620001, 579 pages, 27.5 s
against 2.6 s before), so computing every pdf-text row of legislature 56 again takes about 70 minutes once. Through
Django's test client on the copy `/checks/56/` (200) states that there is no tolerance and what the second reading
leaves out, and the row of 56K1778001 says that 16 pages are in a font that gives no letters. Not checked: PostgreSQL
(no model or migration changed; CI runs the tests there), a browser, the whole legislature (checkpoint CP-1).
1,354 tests run on SQLite in memory and pass (39 skipped, one of them the test that waits for PDF-6);
`makemigrations --check --dry-run` finds no change; `openspec validate fix-pdfwords-check-side` passed before the
change was archived.

2026-12-27, PDF-7 after review, same branch and copy. Four rules were corrected, each with a test written first that
failed before the change (the figures of the entry above are those of its run; this run's follow): (1) a spot of overlapping letters counted for every line of its stored block, however far
from it; a stored block has one box, so each printed line now gets its share of the block's height, from the top, and
a spot counts only for the line whose share it meets; (2) and (3) spots and not-text areas were placed without the
page's /Rotate, and with the MediaBox's origin subtracted where pdfplumber does not subtract it; both are now placed
where the stored blocks place the same letters, measured on pdfplumber's output for four turns and three MediaBoxes,
and a turned page with a not-text area no longer stops the check with an error; (4) letters PDFium reads with a Unicode
value inside a not-text area were only counted in the detail; they now count as letters only the second reading gives,
so such a row disagrees and says so. A probe of text set sideways on an upright page (the landscape tables) showed
that there the stored lines of a block lie side by side, so a share of the block's height is no line; letters that do
not read across the page as stored (PDFium's matrix of the character, turned by /Rotate, more than 1 degree off the
page's width) now give no spot, only a count in the detail (`spots_sideways`), and their lines count apart. The checks page now says which letters are rendered (clipped, near white or
see-through ones) and that dark letters and letters under a shape drawn later are kept. All 110 pdf-text rows of the
25 regression dossiers were marked out of date on the copy and computed again with `cross_check 56 --dossier <code>
--check pdf-text`, three times (after the first three corrections twice, the same rows both times, and after the rule
for sideways letters once, the same rows again, with 0 sideways spots): 74 agree and 36 disagree as before; one row changed, 56K1821001,
from 477 to 471 layered lines and 37 to 43 apart. Of the 6 lines, 3 on p. 169 are the Dutch text stored twice
("AAddvviieess"), in the block of a spot but not on its line: apart, rightly. The other 3 lie on pages with two texts
drawn over each other: 2 on p. 170 are the two texts read as one line, their spot 3 to 4 pt outside the line's equal
share in a block whose lines are not evenly spaced, and 1 on p. 171 differs by a "3" at its end that the second reading
does not give there (whose layer it is was not established), its nearest spot on the next line. A named residual: an
equal share misses a spot by a few points where a block's lines are not evenly spaced, and the miss counts a line apart,
towards a disagreement, never towards a row not comparable. Over
the 110 documents 479 lines are counted as layered. The same uneven spacing can also put a spot in the share of the
line next to its own, which would count that line as layered (towards a row not comparable): the 471 lines of
56K1821001 still counted as layered were not checked line by line for it, so it is not excluded. pdf-text took 382 s by the command's own count before the rule for
sideways letters and 469 s after it, summed over the 25 runs (497 s wall time); the matrix asked of each letter costs
about a tenth (56K1921001, 284 pages, read twice each way: 13.4 and 13.5 s against 12.0 and 12.1 s), the rest is the
load of the machine, shared with other work. So pdf-text takes about 0.06 s a page and all of legislature 56 (88,666
pages) about 90 minutes, once. The first measurement was quoted as 398 s in the entry above and 380 s in
docs/DEPLOYMENT.md, which run gave which was not recorded; docs/DEPLOYMENT.md now gives the 469 s of the last run.
amendment-numbers was not run again: the text the second
reading gives is unchanged by these corrections (they place spots and areas only). Through Django's test client on the
copy `/checks/56/` (200) gives the new wording. 1,360 tests run on SQLite in memory and pass (39 skipped, one of them
the test that waits for PDF-6); `makemigrations --check --dry-run` finds no change; `openspec validate --all` passes.

2026-12-29, PDF-7 brought up to the stored blocks of PDF-6, on branch `fix/pdfwords-check-side` with
`fix/pdftext-not-text` merged in, on two copies of the local database, reading only the snapshot archive, no request to
any site. The test tagged `waits-for-pdf6` runs and passes; the four tests (11 cases) that looked for "(cid:" in the
stored text now select the blocks by their role. Three faults were fixed, each with a test that failed before:
(1) PDFium gives a glyph without its "no Unicode value" mark when the glyph number falls on a right-to-left letter (glyph
1658, the bullet of a Calibri or Source Sans Pro passage, as U+067A), because its right-to-left handling replaces the
mark; reproduced with a font of the tests, where the neutral characters beside it lose the mark too. Such a letter in a
font for which PDFium gives no value for some other glyph of the file is now a glyph without a letter. On the stored texts with
not-text areas, the reader of the branch before this change read 16 such letters inside areas of 56K1328001, 50 of
56K0963029 and 30 of 56K1766004; now none, with the same count of glyphs without a letter and no letter outside an area
changed (both readers run on the same texts). (2) A stored line with letters missing (U+FFFD) was not counted among the
lines a font gives no letters for. (3) A readable letter can stand over the box of a glyph without letters, its centre
inside that area: the "3" of a footer's "3e" beside the raised Calibri "e" (56K1368001 p. 139, the one such letter in
the probe below). The second reading left it out and the row would have disagreed; a readable letter of an area that the
stored text of the page holds beyond what is read outside the areas is now matched with it. Areas of page headers and
footers are left out like any other and counted apart (`not_text_margin`). None of the 235 texts below has a margin
area, so three documents that have them were probed, reading only: the current `pdftext` run in memory on the archived
PDF (their stored texts are older) and the second reading given its areas. 56K1368001 (483 areas, 17 in margins),
56K1526001 (449, 14) and 56K0866001 (23, 10): on every page, no letter or digit only on one side and none readable in
an area left unmatched; one line of 56K0866001 does not stand as one run (not looked into). The versions stay `pdfium-text-0.2`, `text-rules-0.2` and `heading-count-0.2`: no database but
copies for this branch holds rows of them.

Before and after on the 34 dossiers of PDF-6 (its 31 regression dossiers and 56K1328, 1775 and 1778; 235 stored texts,
all `pdftext-0.8`, and 89 amendment sheets): `var/wt/pdf5_before.sqlite3`, a copy of `var/wt/fix.sqlite3`, with the check
of `main` (run from an export of `fix/pdftext-not-text`, whose `crosscheck` folder is the same), and `var/wt/fix.sqlite3`
with this branch's, the stored digests of the rows marked out of date first (derived
rows only), `cross_check 56 --dossier <code> --check pdf-text --check amendment-numbers`. pdf-text: 192 agree, 12 within
tolerance, 31 disagree before; 198 agree, 35 disagree, 2 not comparable after. amendment-numbers: 79 agree and 10
disagree before; 83 and 6 after. The run with the branch was made twice, before and after narrowing the rule for the
lost mark to right-to-left letters, with the same verdicts and figures. Over the 235 texts: stored lines that do not
stand as one run 29,950 before and 2,991 after; letters only in the stored text 1,151,652 and 124; only in the second
reading 1,248,609 and 1,470; no letter with a Unicode value in any not-text area. Of the letters only in the stored text
before, the check of `main` counted among them the reasons of the areas, which it took for text.

The 21 rows whose verdict changed:

- 4 amendment-numbers rows, disagree to agree: the heading PDFium's hyphen mark hid (56K0714010) and the hidden
  amendment 8 of the second count (56K1243003, 006, 010).
- 5 pdf-text rows, disagree to agree: the cover of 56K0191011, drawn twice (404 copies); table rows of 56K0853007,
  looked up cell by cell (863 lines apart before, none after); and 56K1328001, 1766004 and 1778001, whose reasons are no
  longer counted as stored text and whose glyphs without a letter are left out on both sides.
- 1 within tolerance to agree: 56K1550006 (12 white letters not painted).
- 9 within tolerance to disagree, because no share is tolerated: 56K0963020 and 1127012 (PDFium gives a raised "1" or
  "d" in the middle of "6e-bis", the stored text puts it on a line of its own),
  1754001 (lines ending in a raised footnote number), 1537001 and 003, 1785001, 1847001 and 1550001 (columns or table
  heads read as one line) and 1538001 (a digital signature's stamp over the name). The first lines apart of each were
  read, not all of them.
- 2 within tolerance to not comparable (`overlapping-layers`): 56K1243001 and 1859001, two texts drawn over each other.

The four cases: 56K1778001 agrees (31,103 characters inside not-text areas, none readable); 56K1328001 agrees; 56K1619001
still disagrees, with no letter differing and 4 lines apart (6 before; 504,334 letters only in the stored text and
481,222 only in the second reading before); 56K1775001 disagrees before and after with other figures (124 letters only
in the second reading and 20 lines apart before; 49 only in the stored text and 30 lines apart after). The letters
missing from the second reading are on slides (pp.11-13, 16 and 19) and are a fault of the check's reader: a letter is
drawn several times at one place, first in the colour of the slide; PDFium's text page gives only that first drawing, and
the second reading leaves it out as not painted, so the visible drawing on top is lost (seen on p.11: six text objects
with the same bounds, and hiding the other five changes the page). Of 54 letters and digits so left out on pp.11, 12, 16
and 19, 22 have another text object over them; what paints the others was not found. The lines apart on pp.4 and 15 have
no letter missing: PDFium gives their words in other lines. The rule is that of PDF-7 as first built and is not changed
here; it makes a row disagree and hides nothing.

The new second reading took 1,427 s by the command's own count for the 235 texts (11,929 pages) and the 89 sheets,
against 102 s with the check of `main`, on a machine shared with other work. Through Django's test client on the work
copy `/checks/56/` (200) gives the new wording and no reason of an area as text. Fault (3) was fixed after the run of
the 34 dossiers; it changes nothing where no readable letter lies in an area, which was so for all of them (the rule run again on
56K1328001, 1766004 and 1778001 gives the stored verdict, summary and detail). 1,617 tests run on SQLite in memory and
pass (38 skipped); `makemigrations --check --dry-run` finds no change; the only new migrations are PDF-6's
(`legislation` 0011 and 0012). Not checked: PostgreSQL (no model or migration added here; CI runs the tests there), a
browser, the whole legislature (checkpoint CP-1), and PDF-7's own regression dossiers that are not among the 34, whose
texts are older in this copy.

2026-12-29, PDF-7 after a second review, same branch. Findings were reproduced first; each change of the code below has
a test that failed before it. (1) A readable letter of a not-text area was matched with any stored letter of the page
that the second reading did not give, so a lost letter and an extra one at different places hid each other; it is now
matched only where a stored block whose box meets the letter's box holds it (a block that holds that letter elsewhere in
it can still stand for it). (2) A page whose only difference was such a letter was not among the pages named as
differing; it is now, and `/checks/56/` shows the count. (3) The coded pages were only counted: the row's detail now
lists them all (`coded_page_numbers`) and the summary names the first 20 and how many more there are. (4) The checks page
and the specification now say a known fault of the second reading: where a letter is drawn several times at one place
PDFium gives only the first drawing (reproduced with a built file: a word drawn white and then black on the same spot
is not given at all, the white drawing being left out as not painted). It is stated, not fixed. (5) The limit of the
right-to-left rule was stated too narrowly: a neutral glyph number of the same run that PDFium writes as a letter, a
modifier letter or figures is still given (46 of the glyph numbers 1 to 2999 beside glyph 1658, in either order, on
built files; "R" for glyph 174). The code is unchanged there: nothing tells such a value from a real letter of the font,
and it can only push a row towards a disagreement. (6) Wording: the right-to-left rule applies to a font for which
PDFium gives no letter for some other glyph of the file, and the lines looked for are those of 8 letters or digits or
more. The versions stay as they were: only work copies hold rows of them.

Run again on the 34 dossiers above, on `var/wt/fix.sqlite3`: the stored digests of their rows were marked out of date
(derived rows only), then `cross_check 56 --dossier <code> --check pdf-text` for each dossier and the same with `--check
amendment-numbers`, from the archive, no request. pdf-text: 235 rows computed, 198 agree, 35 disagree, 2 not comparable;
amendment-numbers: 89 computed, 83 agree, 6 disagree. No verdict and no measure changed (2,991 lines apart, 124 letters
only in the stored text, 1,470 only in the second reading, none readable in a not-text area). What changed in the rows:
`coded_page_numbers` is new, the 9 summaries with coded pages name them (323 pages in 56K1619001), and each entry of the
differing pages has its count of letters read in areas. pdf-text took 626 s by the command's own count for the 235 texts
(11,929 pages), the 89 sheets 55 s. Through Django's test client on the copy `/checks/56/` (200) gives the new wording and
no reason of an area as text. No readable letter lies in a not-text area in those 235 texts, so the matching of (1) is not
exercised by them: the read-only probe of the three documents with margin areas was run again with it, and the one such
letter, the "3" of 56K1368001 p. 139, is matched (nothing only in the stored text, none left unmatched); 56K1526001 and
56K0866001 have none. 1,620 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check
--dry-run` finds no change; `openspec validate --all` passes. Not checked: PostgreSQL, a browser, the whole legislature.

2026-12-29, the preliminary draft's heading printed in one block with its title (`sections-0.3`), on copies of the local
database (SQLite backup API; no request to any site). In 5 of the 1,698 stored main documents of bills (56K1118001,
56K1715001, 56K1902001, 56K1915001, 56K1932001) the stored text holds the heading, the line that says the draft was
submitted to the Council of State and the draft's title as one block, so no preliminary draft was marked and the
commentary on the articles ran on into it. Every main document was read once with the code of `main` (with `basis-0.3`)
and once with the fix: these 5 differ and no other. Each gets its preliminary draft (56K1932001 two). 12 commentary
passages that were the draft's own articles are gone (all 12 were stored in the bill's numbering, so they could be shown beside its articles: 16,908 to 16,896 passages,
12,218 to 12,206 shown, 4,690 listed only before and after), and the passages of the last article of the
commentary now end before the draft. `cross_check 56 --check document-parts`: 207 agree and 16 disagree before, 211 and
12 after: 4 of the 5 now agree, and 56K1932001 still differs because it prints two drafts (pp. 19 and 26, the second
headed "VOORONTWERP VAN WET (2)") and its PDF bookmarks only the first. The counts of reworded or removed paragraphs with a passage beside them are the same for the five dossiers.
1,530 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run`: no changes.

2026-12-29, a draft heading in lower case needs the submission line (`sections-0.4`), on a copy of the local database
(SQLite backup API; no request to any site). In 6 government bills the words "Voorontwerp van wet" / "Avant-projet de
loi" opened a preliminary draft where none is headed, seen on the printed pages: a small-capitals sub-heading of the
Council of State opinion (56K0288001 p. 50, 56K0768001 p. 27, 56K1822001 p. 24), a field of the impact-analysis form
(56K1177001 p. 73, 56K1181001 p. 119) and the subject of an employers' federation note (56K1780001 pp. 324, 374). Every
genuine draft heading not in capitals carries the line saying it was submitted to the Council of State. All 1,700
stored main documents of bills were read before and after: these 6 differ and no other (5,064 to 5,055 parts, 16,906 to
16,932 passages; "before" is `sections-0.3`, not the earlier `sections-0.2`). 26 passages are added, the Council of State's remarks on the articles of the cooperation agreement in
56K1822001, which stood in the false draft; opinion passages are listed only, so none stands beside a change. Four
passages there before (Dutch and French of 56K0288001 article 20 and of 56K0768001 article 13) now run on over what the
false part held, which is not about their article: a later remark of the Council, the signatures and, in 56K0288001, a
footnote. In 56K1780001
the annexed note now stands in the part headed as coordination that runs before it. `cross_check 56 --check
document-parts`: 211 agree and 12 disagree before, 217 and 6 after. None of the 6 is a false draft heading: second
drafts the bookmarks do not name (56K1379001, also a second opinion; 56K1897001; 56K1932001), further bill headings
(56K1538001, 56K1951001) and an opinion the headings do not find (56K1593001).
1,532 tests run on SQLite in memory and pass (38 skipped).

2026-12-29, where an opinion's passages end (`passages-0.5`, `basis-0.4`), on a copy of the local database (SQLite
backup API; no request to any site). A passage of the Council of State ran on over the sub-headings that follow it, the
signatures and the footnotes behind them, and article headings under the examination of an agreement were said to number
the preliminary draft (both seen on the printed pages: 56K0288001 pp. 49-50, 56K0768001 p. 27, 56K1822001 p. 24). All
1,698 stored main documents and 501 reports were read before and after. 320 of the 2,398 opinion passages, in 139 of the
146 documents that have any, now end earlier; no passage starts or is headed otherwise, none is added or gone, and no
commentary, report passage, vote sentence or discussion count differs. In 10 assent opinions (56K0288001, 56K0482001,
56K0619001, 56K0623001, 56K0768001, 56K1207001, 56K1637001, 56K1660001, 56K1741001, 56K1822001) all 100 passages stand
under the examination of the agreement, and the numbering is now stored as not established. Known limits: a footnote
printed behind the line that now ends a passage is no longer part of it, though the passage may print its number; a
footnote at the foot of a page before that line stays inside it; a sub-heading in ordinary letters inside a longer block
is not read unless it is a numbered division; article headings that are not recognised (such as "Artikel 78 en Bijlage
1") still let the article before run on, and a French passage can still end with the next article's Dutch heading.
1,545 tests run on SQLite in memory and pass (38 skipped); `makemigrations --check --dry-run`: no changes.

2026-12-29, cross-check fix item PDF-8 (a file that holds its document twice; `pdftext-0.9`, `text-rules-0.3`), on branch
`fix/pdf-duplicate-copy`. No request to any site. The rule: the file has an even number of pages, the words of its
second half stand on the same pages of its first half for 0.95 or more of the longer half's words, every page shares at
least half of its words with its counterpart, each half holds 100 words or more, and the two halves are the same text:
the same letters and figures and the same numbers, however the lines and pages broke, and in the same order on a page
that holds those of its counterpart, and no page both has numbers its counterpart lacks and lacks numbers it has. The plan of the item also named a
later bookmark with the document's name as a sign on its own; it is not used, because 56K1471004 (32 pages) bears such a
bookmark at page 13 over the report of another committee (rendered and read: annexes, not a copy; its halves share 0.22
of their words).

Surveys, both read only: (1) PDFium's text and bookmarks of all 4,118 archived PDFs (92,096 pages): one file,
56K1538001, has a second half that reads as its first (0.9948 of the words, page by page); the next highest share is
0.63 (56K1127008, 4 pages); no file repeats a top-level bookmark title. (2) The rule without its last condition, on the stored blocks of
all 4,113 stored texts of a copy of the local database (88,779 pages; most of them read with `pdftext-0.2`): it fires on
56K1538001 alone, from page 165. Pages 1, 61, 68 and 164 of that file were rendered beside pages 165, 225, 232 and 328
and are the same; pages of 56K1471004 and 56K1897001 (a bookmark named after the document with no page) are not doubled.

The 31 regression dossiers of the PDF items (56K1538 among them; 229 stored texts) were read again from the archive on
`var/wt/fix.sqlite3` with this branch (`import_texts` in both scopes, `import_reports`, `import_amendments` with
`--archive-only`, then `match_names`, `read_discussion`, `find_versions`, `build_change_summary` and `cross_check 56
--dossier <code>`), against `var/wt/pdf5_before.sqlite3`, a copy made before with the rows of `main`. Stored blocks: 228
texts are the same block for block; 56K1538001 has 164 pages and 3,028 blocks, which are those of the first 164 of its
328 pages before (6,056 blocks). Its parts went from 25 to 12 (no second bill, preliminary draft or opinion). Versions
(78), amendments (655) are as many as before. Cross-checks, all 31 dossiers, the same before and after but for three rows
of 56K1538001: document-parts 16 agree, 1 disagree, 1 not comparable before and 17 agree, 1 not comparable after;
version-bounds 7 agree, 27 within tolerance, 18 disagree, 45 not comparable before and 7, 28, 17 and 45 after: the row of
document 001 is within tolerance, not agreement, because the run of numbered articles starts 4 blocks after the finder's
chapter heading; the PDF's bookmark puts the bill on pages 61 to 68 and every answer lies there. pdf-text stays 193
agree, 34 disagree, 2 not comparable: the row of 56K1538001 still disagrees, on 7 lines of 3 pages (14 of 6 pages
before), and says that PDFium reads 99.2% of the words of the two copies alike. amendment-numbers 83 and 6,
sheet-signatories 69, 1 and 19, change-counts 24 and 12, document-facts 229, page-rules 27 and 4, unchanged.

Through Django's test client on the copy, `/d/56K1538/doc/001/` (200) says "164 pages. The file holds the document twice
from page 165; the second copy is not stored.", the XML has `pages="164"` and `second-copy-from="165"`, the JSON of the
dossier's documents and `documents.csv` name page 165 for that document alone. Not checked: PostgreSQL, a browser,
the whole legislature read again (checkpoint CP-1).

Changed after review, the same day. The shares alone took an amendment sheet of two different amendments under one long
justification for two copies (built in a test: page 2 was dropped and both checks agreed). So the two halves must now
also be the same text (the last condition above); the pdf-text rules test the same with PDFium's words, the
amendment-numbers check leaves the second half out only when its own reading finds the same headings in both, and the
bulk import's run log names the second copy. The surveys and the 31-dossier run above were made before this change and
were not repeated: the new condition only narrows the rule, so it can fire on no other file. Repeated on 56K1538001,
extracted afresh: the rule fires from page 165; in the first way's reading and in PDFium's each half holds 462,783
letters and figures and 9,512 numbers, the same in both halves; 153 of the 164 page pairs hold the same letters and
figures, all in the same order; on the other 11 some text stands on a neighbouring page, and none of them has numbers
both added and missing. The pdf-text verdict computed
again has the summary of the stored row. 1,646 tests run on SQLite in memory and pass (38 skipped); `makemigrations
--check --dry-run` finds no change; `openspec validate --all` passes (31 items).

2026-12-31, cross-check fix item AMD-1 (signature lines; `amendments-0.4`), on branch `fix/amendment-signature-lines`. No
request to any site. The reader of the branch and that of `main` were run on the stored text of all 804 sheets of
legislature 56 read in bulk and compared amendment by amendment. Of 5,963 amendments 523 were not read before and 351
are not read after: 172 are gained, none is lost. Of those read before and after, 36 changed: in 27 of them names had
been stored as words of the amendment, because one line of the group was misprinted or held an elided name ("Roberto
d’Amico"); in the others the end of a sentence ("Geneeskunde van België (KAGB).") or a sentence that opens with "De
minister" had been stored as a signature. The changes to these 36 were read one by one; the 172 were not all compared
with the printed page. `import_amendments 56 --archive-only` (804 sheets read again, no request, 77 seconds),
`match_names 56` and `cross_check 56 --check amendment-numbers --check sheet-signatories` on a copy of the work
database: sheet-signatories 716 agree, 13 disagree, 75 not comparable before and 730, 10 and 64 after; the 14 rows that
moved now agree, and no row got worse. amendment-numbers 768 agree and 36 disagree, unchanged.

Changed after two reviews, the same day: a name could be kept in the text without a word (under wording that is never
closed, behind a heading on two lines, before a full stop, over or under a misprinted line), and names listed inside a
text were taken for signatures. An amendment is now not read when a line of its text reads like a signature by its group,
or when text other than a footnote follows the names in the same column. On all 804 sheets every amendment
that was read is read with the same text and names before and after this change, and 19 that were already not read name
this reason too, so the rebuild above was not repeated. Three amendments that are read
have no signature line (56K0909017 no. 63, 56K1113002 no. 3, 56K1532004 no. 5): their sheets print none. Known limit: a
misprinted name whose group the sheet prints nowhere correctly can still stay in the text when more text follows it, or
when it ends on a punctuation mark.

2026-12-31, cross-check fix item AMD-2 (misprinted headings; `amendments-0.5`), on branch `fix/amendment-headings`. No
request to any site. The reader before and after was run on the stored text of all 804 sheets of legislature 56 read in
bulk and compared amendment by amendment: 351 amendments not read before, 289 after; 62 are gained, none is lost, one
that no heading had been found for is found and read (56K1480003 no. 14, on a page in three languages), and no amendment
read before has other text or names. Dutch is the left column and French the right one on all 804 sheets by their running
text; eight sheets print a heading in the other column's language. Two amendments are not read because the headings side
by side print different numbers (56K0743003 no. 48 and 56K1435005 no. 31). `import_amendments 56 --archive-only`,
`match_names 56` and `cross_check 56 --check amendment-numbers --check sheet-signatories` on a copy of the work database:
sheet-signatories 730 agree, 10 disagree and 64 not comparable before and 741, 10 and 53 after; amendment-numbers 768
agree and 36 disagree before and 769 and 35 after; no row got worse. The 35 left were listed with the lines the second
reading finds: they come from the counter's own patterns or from a misprint of the sheet, which is a later item.

Two independent reviews built sheets the reader got wrong without a word (a name that begins with "De" or "Van", two
numbers exchanged, a withdrawal under a heading in the other language, German text on a page without the three columns, a
numbered sentence taken for a heading); each is now read rightly or not read, with a test. None occurs on the 804
sheets, whose result is the same before and after these changes. The gained amendments were compared with the extracted
text blocks by a script, not with the printed pages.

2026-12-31, cross-check fix item HDG-1 (the check's own counting of headings; `heading-count-0.3`, `sheets-rules-0.2`),
on branch `fix/sheet-heading-counter`. No request to any site. `cross_check 56 --check amendment-numbers` on a copy of the
work database whose sheets were read by `amendments-0.5`: of 804 sheets 769 agreed and 35 disagreed before; 802 agree and
2 are "the sources differ" after, none disagrees. The two print different numbers over one amendment: 56K0743003, page 64
(Dutch 48, French 47) and 56K1435005, page 8 (Dutch 31, French 30). Seven sheets print 17 headings in one language in
both columns (56K1113003, 56K1405010, 56K1405015, 56K1405016, 56K1550002, 56K1907002, 56K1912005); they agree, and the
row names the heading. The counter no longer takes eight lines on seven sheets that are references in lower case.

An independent review ran the rules on the cached second reading of all 804 sheets and found no wrong verdict, one
heading not counted (56K1480003 no. 14 in German, a column the reader leaves out too), and invented sheets that were
judged wrongly, among them a lost amendment under a number printed twice in one column; each has a test now. The
counter and the reader know nearly the same forms of a heading, each by its own rules, so a form neither knows is missed
by both. No printed page was compared by eye.

2026-12-31, cross-check fix item AMD-3 (targets and proposed wording; `amendments-0.6`), on branch
`fix/amendment-targets-wording`. No request to any site. The reader before and after was run on the stored text of all
804 sheets of legislature 56 and compared amendment by amendment: 289 of 5,964 amendments not read before, 127 after;
164 are gained and 2 are no longer read (56K0909027 no. 91 and 56K1754005 no. 7: their marks do not tell the wording
from the instruction, and they had been read wrongly). Of the amendments read before, 38 have other parts: some thirty
had wording stored as instruction or the reverse, others a second article or a footnote stored as an instruction.
90 amendments carry a note that says which quotation mark of the sheet failed and by what the wording was told.
`import_amendments 56 --archive-only`, `match_names 56` and `cross_check 56 --check amendment-numbers --check
sheet-signatories` on a copy of the work database: sheet-signatories 741 agree, 10 disagree and 53 not comparable before
and 753, 11 and 40 after; amendment-numbers 802 agree and 2 "the sources differ", unchanged. One sheet that agreed is not
comparable now, since an amendment gained on it carries a misprinted name (56K1532004), and one that could not be
compared disagrees: an author listed on the dossier page signed no amendment (56K0289004).

The result was checked by a means the reader does not use: the sheets print instructions in bold and wording in italic.
Over all amendments that are read one has a paragraph whose type does not fit its part, 56K1018002 no. 1, where the
sheet sets the first line of the wording in bold. The printed pages of the amendments that had been read wrongly and of
26 gained ones drawn at random were looked at, and agree. Three independent reviews built sheets the reader got wrong
without a word (a lettered list inside the wording, "2 euro" under "m2", an instruction behind wording that never
closes); those are now read rightly or not read, with tests. Known limits: columns that both misprint the same mark in
the same way, and wording that itself gives orders in the words of an amendment, can still be divided wrongly when
nothing on the sheet shows it. The 127 left are mostly lines in capitals, text across both columns and tables, a later item.

2026-12-31, cross-check fix item AMD-4 (lines in capitals, annexes, tables; `amendments-0.7`), on branch
`fix/amendment-capitals-annexes-tables`. No request to any site. The reader before and after was run on the stored text
of all 804 sheets of legislature 56 and compared amendment by amendment: 127 of 5,964 amendments not read before, 27
after; 100 are gained, none is lost, and the parts and names of those read before are the same. 22 amendments carry a
proposal annexed to them as parts of their own. 11 say that an annex behind the names was not read, and 12 that a table,
or text across both columns, was left out of the justification. `import_amendments 56 --archive-only`, `match_names 56`
and `cross_check 56 --check amendment-numbers --check sheet-signatories` on a copy of the work database:
sheet-signatories 753 agree, 11 disagree and 40 not comparable before and 757, 11 and 36 after; amendment-numbers 802
agree and 2 "the sources differ", unchanged.

The 27 left, by what the reader says (some amendments have two reasons): seven print a table inside the amendment, six
no article after the heading, four a quotation mark that nothing pairs, four a line in capitals of unknown meaning, two
different numbers side by side, and the others an instruction or its wording that is missing, a second justification, or
an annex that the instruction puts in place and that is not read.

Two independent reviews: the first compared the gained amendments with the printed pages and found three stored wrongly
and five with cells of a table as justification; the second found none stored wrongly. Sheets they built that the reader
got wrong without a word are now read rightly or not read, with tests. Known limits: single cells of a table can stand
among the paragraphs of a justification, which the note says; a justification that goes on in both columns on the page
after the names is called an annex; names without a party on that page are not read as signatures.

2026-12-31, cross-check fix item SIG-1 (who put a sheet forward: what each source prints; `signatories-0.2`,
`signatories-rules-0.2`, `sheets-rules-0.3`), on branch `fix/sheet-signatories-search`. No request to any site.
`cross_check 56 --check sheet-signatories --check amendment-numbers` on a copy of the work database whose sheets were read
by `amendments-0.7`: of 804 sheets 757 agreed, 11 disagreed and 36 could not be compared before; 756 agree, 42 are "the
sources differ", 6 cannot be compared and none disagrees after. In the 42 the sheet misspells a member (28 sheets), the
dossier page misprints one ("Alexis, Rons", "Alfred, Ronse"), the page lists an author who signs nothing (13), or a
person signs whom the page does not list (2); some have two of these. Each difference was found again by a second search,
of all stored text of the sheet and of the stored page. The 6: no signature line was read on 56K0125004, 56K0651002 and
56K0714007, the names under three amendments of 56K0502004 could not be read, the page lists no author for 56K0990004, and
56K1280045 agreed by mistake before: a name stands under its amendment 84, which was not read.
amendment-numbers is unchanged (802 agree, 2 "the sources differ"); the seven sheets that print a heading in the wrong
language now show both printed headings in the row.

An independent review compared each of the 42 with the text of the archived PDF and with the stored page and found no mistake
of a program. It found the wrong agreement of 56K1280045 and built sheets the check judged wrongly (a signature printed with
the family name first or as an initial, one misprint in both sources, an unknown member key); each has a test now. Known
limits: the second search reads the same stored text as the reader, so a name the PDF text itself lacks is missed by both, and
a name the reader took from a list for a signature is found again there; the nearest name is a hint and joins nobody.

2026-12-31, cross-check fix item BND-2 (the wording a document shares with another one stops at what is printed around a
text; `alignment-0.2`), on branch `fix/bounds-hard-boundaries`. No request to any site. `cross_check 56 --check
version-bounds` on a copy of the work database, 1,240 documents: 195 agreed, 359 were within the tolerance, 220 disagreed
and 466 could not be compared before; 308, 318, 148 and 466 after. The shared wording gives the first and last paragraph of
the stored version in 551 documents (401 before). Two rows got worse: in 56K1181009 the last article was reworded and the
run now ends two paragraphs early, where it had ended right by chance; in 56K1549006 the shared wording answers for the
first time and starts four paragraphs late, at an amended article. None of the versions stored for legislature 56 holds,
between its first and last paragraph, a block that the new rule takes for the address, a type heading, a dating line or a
signature. Of the 148 left, 122 differ in the shared wording alone; most are texts whose first or last article was
amended, which is a later item.

An independent review built documents the first form of the rule got wrong (a memorandum that quotes article 1, the King's
preamble, a misread article heading, page 2 judged for several documents at once); each is read rightly now, with a test,
and one more document of legislature 56 (56K0584004) came out right by it. Known limits: a table inside a bill that prints
two dates under each other, or a cell with only the word "Voorstel", would cut the shared wording there; a dating line
run into the last article does not stop it; a treaty behind a bill that was almost wholly reworded can be taken for the
bill. No printed page was compared by eye.

2026-12-31, cross-check fix item BND-6a (where a version starts and ends; `stagefinder-0.4`), on branch `fix/version-ends`. No
request to any site. The finder before and after was run on all 1,240 version documents of legislature 56 and compared one
by one. Five stored versions had a wrong start or end and are corrected: 56K0288003 went on into the cooperation
agreement (it ended on page 31, now on page 3), 56K1038003 into the tables of the accounts, 56K1314001 and 56K1766001 held
the King's closing line or the promulgation formula, and 56K0986001 missed its misprinted first heading. Six documents
have a version that had none: 56K1489006 (4,574 paragraphs, nearly all of articles), with 56K1489007 that points to it;
56K1619001 and 56K1620001, one file with two bills, told apart by the dossier's title; and 56K0713003, three articles before
their tables, with 56K0713004 that points to it. Eleven documents hold only some articles of a bill or a second bill the committee split off: where their
text stands is now kept, apart from the versions; the dossier page says so and nothing compares them with the whole bill.
No other version changes.

`find_versions 56`, `build_change_summary 56`, `read_discussion 56` and `cross_check 56 --check version-bounds --check
change-counts --check document-parts` on a copy of the work database: version-bounds 195 agree, 359 within
tolerance, 220 disagree and 466 not comparable before; 204, 363, 222 and 451 after; no row that agreed or was within
tolerance is worse. Of the five corrected versions four still disagree because the other
methods run on into the agreement, the tables or the closing line; those are fix items of their own. 56K1620001 disagrees
because one bookmark covers both bills, and 56K0713003 because the articles run on into the tables for another method.
change-counts: the 584 comparisons as before, and four new ones that agree; document-parts is unchanged. Together with BND-2 (above)
version-bounds gives 317 agree, 322 within tolerance, 150 disagree and 451 not comparable.

An independent review read the start and end of all changed documents in the stored text and found them right. It built
documents that the new rules cut wrongly (a chapter named after an agreement, an article cut by a page, a table of
contents before two bills, the bill's last paragraph printed again) and two covers with several ranges of articles; all are
corrected, with tests. Known limits: tables printed behind an adopted text without a heading are recognised only when the
main document prints the same words behind the King's line and the bill's last article is unchanged; the article numbers of
a part are those of its cover, before the committee renumbered them.

2026-12-31, cross-check fix item PRT-1 (the parts of a main document; `sections-0.5`, `parts-rules-0.2`), on branch
`fix/parts-as-printed`. No request to any site. `read_discussion 56` (all 1,698 main documents read again) and `cross_check 56
--check document-parts` on a copy of the work database: 218 documents agreed, 5 disagreed and 3 had no bookmarks before; 223,
0 and 3 after; no other check changed. Two documents are read differently. 56K1593001 now has its opinion of the Council of
State (page 160), headed "RAAD VAN STATE AFDELING WETGEVING / ADVIES ..."; 56K1951001 has one bill where the words
"WETSONTWERP" over the columns of its concordance tables had opened four more. In 56K1379001, 56K1897001 and 56K1932001 the
headings were right: a second preliminary draft (and in the first a second opinion), numbered in its heading, stands in the
file one bookmark opens. The row names it and no longer counts it as a difference.

An independent review read the parts of those five documents in the stored text and the bookmarks and found the new answers
right. It built documents the first form of the rules got wrong (a numbered heading in the file of the impact analysis, the
same number printed twice, a second bill behind the coordinated text); each is corrected, with a test. Known limits: a table
under an annex heading behind the bill can still open a second bill, and a table before the bill can open it too early; the
coordinated text of 56K1593001, whose heading is not known, still counts as part of its bill.

2026-12-31, cross-check fix item BND-3 (a range where the words at the edge of a text are not shared; `alignment-0.3`), on
branch `fix/bounds-amended-edges`. No request to any site. Where the first or last article was amended, the words shared
with another document stop before the edge of the text. The method now says from which to which paragraph the edge may lie;
a paragraph outside that range is a difference, and one inside it is allowed but not confirmed. `cross_check 56 --check
version-bounds` on a copy of the work database, 1,240 documents: 317 agreed, 322 were within the tolerance, 150 disagreed
and 451 could not be compared before; 365, 376, 29 and 470 after. No row that agreed changed, and the two that
BND-2 made worse (56K1181009, 56K1549006) are as they were before it. In 145 documents an edge is left open; in 47 of them
two other methods still give the same paragraphs. In 19 the shared wording is the only other method and leaves an edge
open: they are "cannot be compared" now, and the row says why (18 disagreed before; 56K0931001 was within the tolerance).

Of the 29 left, 20 are texts with an annex behind them that the methods end differently, 2 number their articles with
decimals, 4 are versions BND-6a corrected and that other methods still read too long, and 56K0619001, 56K0713003 and
56K1620001 have causes of their own; all are later items. Two independent reviews built documents the first forms got wrong (a
version that ends exactly where the shared words end, or starts below a first article rewritten at length, was counted as
confirmed; the tolerance at the start was added to the range; a sentence about a minister was taken for the King's order);
all are corrected, with tests. Known limits: a wrong version whose edge lies inside the range is not found by the
shared wording, only by the other methods; an annex behind an adopted text that the bill does not print can be taken for
an amended last article.

2026-12-31, cross-check fix item BND-4 (the run of numbered articles starts at the headings above article 1;
`article-run-0.2`), on branch `fix/bounds-article-run`. No request to any site. The run started at article 1, and a tolerance
of 6 paragraphs covered the chapter heading that the stored version includes. It now starts at the heading of the first
division, read by its number, and the tolerance is gone: any difference is a disagreement. It also reads the articles a
code numbers by book ("Art. 1.12"; 56K1399003 and 56K1399007) and a King's line without its comma, and leaves out the order
to publish the law. `cross_check 56 --check version-bounds` on a copy of the work database, 1,240 documents: 365 agreed, 376
were within the tolerance, 29 disagreed and 470 could not be compared before; 741, 4, 25 and 470 after. No row is worse.

The 4 "within the tolerance" compare the stored version with the PDF's bookmark only, which gives pages; all are laws that
approve a treaty printed behind them. Of the 25 that disagree, 22 have an annex or tables behind the text that another
method takes for text, 56K0619001 is a treaty too, 56K0713003 has tables behind its three articles, and 56K1620001 is one
file with two bills. All are a later item. An independent review built bills the first form of the rule got wrong (a title such as "de
rechtbanken van eerste aanleg" taken for a first division, a chapter with a very long title, a code whose articles open with
"§ 1", a code after a memorandum that comments on article 1); each is corrected, with a test. Known limit: a first division
whose heading has no number, or numbers itself in a form the rule does not know, would be a disagreement; none is in
legislature 56.

2026-12-31, cross-check fix item CNT-1 (how the paragraphs of two versions are paired; `diff-0.4`, `summary-0.4`), on branch
`fix/one-alignment`. No request to any site. `build_change_summary 56`, `read_discussion 56` and `cross_check 56 --check
change-counts` on a copy of the work database, 588 comparisons: 397 agreed, 161 were within the tolerance and 30 disagreed
before; 402, 163 and 23 after; no comparison is further from the count without order than before. The counts of 31
comparisons change. In 56K1803 (Dutch) a list of three documents printed in two articles had tied the wrong articles together:
five paragraphs more are unchanged and six more reworded. Over all dossiers 147 paragraphs fewer are counted as removed and
147 fewer as added. An independent review solved 6,000 random texts and
185 real comparisons with another algorithm and found no better pairing; of the pairs that change, those of an article with
the paragraph whose printed note names it ("vroeger art. 3") went from 8 to 87 and those that contradict the note from 42 to
11. Known and left to CNT-2: in seven comparisons an article loses such a partner to a paragraph that shares more words, and
the longest comparison (56K1256, French) takes about 4 seconds in place of 0.5 (12.8 against 1.65 on a busy computer).

2026-12-31, cross-check fix item BND-5 (annexes, treaties, files with two bills, names of the reasons; `article-run-0.3`),
on branch `fix/bounds-annexes`. No request to any site. No line closes an adopted text, so two methods took the annex behind
it for text. They now stop where the text begins to print what the main document prints behind the bill, or at
a page behind the last article that opens with the heading of an annex. Of several closed runs of articles the one the King closes is the
bill, not the treaty behind it. `cross_check 56 --check version-bounds` on a copy of the work database, 1,240 documents: 741
agreed, 4 were compared with a bookmark only, 25 disagreed and 470 could not be compared before; 770, 0, 0 and 470 after.
No row that agreed has changed. In 24 of the 25 the stored version was confirmed; 56K1620001 is one file with two bills and
an amended last article, and cannot be compared.

The 470 that cannot be compared: 378 only point to another text; 35 point to a document in which no version was found; 23
are of a kind the first way does not read (reports, budgets, proposals to change the Rules, bills sent by the Senate); 19
have an amended first or last article and no articles to compare with; 6 are too long for the first way; 5 point to another text without naming one; 3 are resolutions that were rewritten; 1 holds some articles and
prints none. Agreement is evidence and no proof. Known limits: an annex that the main document does not print behind its
bill, and that has no heading of its own, would still be taken for text; the first way reads the heading of an annex too, so
where only the heading shows it (56K1378028, 56K1531004, 56K1531007 and 56K1634004) the methods are less independent. An
independent review built texts the first form of the rule got wrong (a new last article that resembles a treaty behind the
bill, a decree the King closed in an annex, a replaced annex inside an article, an annex whose first pages were amended);
each is corrected, with a test.

2026-12-31, cross-check fix item PDF-9 (fonts that declare a false depth; `pdftext-0.10`, not final before the last item of
the second PDF series), on branch `fix/pdf-false-font-height` into `pdf-series-2`. No request to any site. The box of a
letter was placed by the font's own `Descent`; Cambria declares 2.46 type heights, so on pages that clip each line to its
area its letters were left out. They are read again: 1,379 letters on pages 139 to 141 of 56K1766001 and page 49 of
56K1382001, and the second reader (PDFium) gives the same letters there. On page 49 three lines of a formula with fractions
now stand in another order than PDFium gives; a formula has no single reading order. In 5 other documents with such
fonts 13 of 302 pages change: words that were broken are whole ("stem opneming" is "stemopneming", 56K0014001), and on 2 pages
of 56K0449001 a bullet "o" set in Courier stands apart from its line, which the item on columns and list marks must join.

2026-12-31, cross-check fix item PDF-10 (letters that cannot be known; `pdftext-0.10` and `pdfium-text-0.3`, not final before
the last item of the second PDF series), on branch `fix/pdf-unknowable-letters` into `pdf-series-2`. No request to any site.
Two PDFs name characters for their glyphs that are not the letters printed, and both readers read the same nonsense. The
form of 56K1641001 has a private code for every letter: its passages are now marked as not text with the font's name, and
the lines that stood apart there fall from 42 to 5. On pages 96 to 102 of 56K1626001 a font's table belongs to other glyphs:
2,256 letters were stored that PDFium did not give; now none. 14 documents hold private codes; each was looked at, and the
passages marked are pictures of a symbol font or that form. A census of the
19,712 embedded fonts of 1,272 documents found no other false table. On a sample of 491 pages that agreed before, no block changed.

2026-12-31, cross-check fix item PDF-11 (letters nobody sees; `pdftext-0.10` and `pdfium-text-0.3`), on branch
`fix/pdf-hidden-letters` into `pdf-series-2`. No request to any site. A letter is stored when a reader of the printed page
sees it. The stored text now follows what is painted in order: a letter under a later opaque shape, without opacity, or in
the colour of its ground is left out. PDFium decides by itself: it hides the text and looks whether the picture of the page
changes. On 1,017 pages of the 240 documents whose readings differed most, the letters that only one reading has fell from
2,524 (1,941 only stored, 583 only PDFium) to 327 (97 and 230); 180 pages came closer and 12 moved further apart, by 1 to
16 letters. What is left on them: letters half under the edge of a cover or under a shaded arrow, which the stored text keeps because
a shading cannot be judged, and letters that PDFium gives of the hidden text where a hidden and a visible one lie on one spot
(56K1821001 pp. 158-169). 491 sample pages that agreed before are stored as they were. One choice differs from the plan: an
image hides no letter, since programs that remove transparency redraw parts of words as images over the letters
(56K1231001 p. 7, "Rechtvaardige"). Known limit: on 42 of the 1,508 pages looked at, 483 letters lie under an image that
does change what is seen (most on 56K0715001 pp. 67-68, 80 each); they are stored, whether the image shows them or not. What cannot
be judged hides nothing either: a clip that is not one upright box, a soft mask or a blend, overprinting in a colour
other than black, a dashed or slanted line, a layer that may be switched off.

2026-12-31, cross-check fix item PDF-12 (type too small to read; `pdftext-0.10` and `pdfium-text-0.3`), on branch
`fix/pdf-tiny-type` into `pdf-series-2`. No request to any site. Both readers leave out a letter in type below 1 point: a mark
nobody can read. On its three pages (56K1244001 p. 106, 56K0597001 p. 37, 56K0963029 p. 218) the letters that only one reading
has fell from 13 to 0.

2027-01-01, cross-check fix item PDF-13 (single letters the check missed; `pdfium-text-0.3`), on branch `fix/pdf-repeats` into
`pdf-series-2`. No request to any site; the stored text does not change. The second reader now reads a sign whose glyph has no
shape from the text the file declares for it, where the sign lies in its line ("CO₂", "145²⁶"); where nothing is declared, only
a raised or lowered stored letter whose neighbours agree may answer for it, never an ordinary letter or a space. It takes a letter for a
repeat only when a letter beside it repeats too. On the same 1,508 pages the letters that only one reading has fell from 327
to 275 (68 only stored, 207 only PDFium), on 54 pages instead of 68; no page that agreed stopped agreeing. On 56K1775001 p. 12 one letter more is
reported. Known limit: where two texts cross and share two letters next to each other, both readings leave out one pair, and
the check does not see it.

2027-01-01, cross-check fix item PDF-14 (new tests for stored lines; `text-rules-0.4` and `pdfium-text-0.3`), on branch
`fix/pdf-line-tests` into `pdf-series-2`. No request to any site; the stored text does not change. Before, the check only asked
whether a stored line stands somewhere in PDFium's text. Now a line that is one printed row stands, also where a program drew
its words in another order, and three faults are counted that nothing showed before: a line cut at an ordinary word space,
words parted or joined otherwise than on the page, and a column stored under the other language. On the same 1,508 pages
(491 that agreed and 1,017 that did not) the lines PDFium does not have fell from 1,646 on 621 pages to 1,158 on 490, 542 cuts
came up on 132 pages and 9,767 spaces on 182. Pages with nothing counted: 862 instead of 856; 39 agree now that did not and 33
that agreed no longer do. Most of the spaces are one fault, loosely set words stored letter by letter ("B e l a s t i n g");
fix item PDF-17 is to end it. Not seen by the check: two columns stored as one line where the file itself draws them row by row,
so that PDFium gives them as one line too. An independent review found a page that made the first form of the check run
forever (type of 1.5 points) and joined columns that it let pass; both have tests.

2027-01-01, cross-check fix item PDF-15 (columns and cells joined into one line; `pdftext-0.10`), on branch `fix/pdf-columns`
into `pdf-series-2`. No request to any site. Cells of a table, a short cell beside an article and the last lines of a text in
two columns were stored joined, two cells in one line. Now a drawn rule that is seen in print parts the words on its two sides,
a gutter that many lines of the page show holds in a short paragraph and past a long label, and the last lines of a text go on
in the columns of the page before. On the same 1,508 pages, of which 450 are stored otherwise than before, the lines PDFium
does not have fell from 1,158 on 490 pages to 566 on 303, and the lines cut too often from 542 on 132 to 519 on 129; the
letters are the same. Pages with nothing counted: 1,019 instead of 862; 159 agree now that did not and two no longer do
(56K1225001 p. 34, one line; 56K0003001 p. 6, the language of a column). Wrong spaces rose from 9,767 to 9,977, all but a few
of them in the letter-spaced words that fix item PDF-17 is to read. More lines joined than before on six pages, by one or two
each, and more cut on five, by four at most. Not solved: a table head whose rules are black on black, so that nobody sees them
(56K1243004 p. 441); two columns on a page that shows its gutter on no more than three lines (56K1872001 p. 3); two names
beside each other in a list of votes (56K0390003 p. 12). An independent review found stretched prose cut where its spaces met
by chance and signs of a table moved into the next cell; both are mended, and each rule now has a test that fails without it.
What the 566 lines are, each counted once (sorted by rules and looked through by hand, so a few may stand in the wrong group):
301 join cells of a table or text boxes of a slide or a chart; in 55 a figure and its label, or two words, are stored without a
space ("1.147de la", 56K1468001 p. 77); in 51 the parts stand an ordinary space apart, some of them one printed line whose parts
the file draws in another order ("Advies 175/2026 - 2/17", 56K1821001 p. 158), some narrow cells (56K1333001 p. 67); 36 are tick
boxes of an impact form and the words beside them (56K1076001 p. 40); 23 are stamps of an electronic signature (56K1333001
p. 142); 19 are letter-spaced words or figures (56K0444001 p. 14); 19 are two names or offices beside each other (a list of votes,
56K1002006 p. 34; two signatures, 56K1641001 p. 186); 15 are two answers, "a. ... b.", in one line (56K1550001 p. 78); 13 join the
two languages (56K1872001 p. 3); in 9 the letters differ too; for 25, many of them formulas and slides, the second reading does
not have a part of the line as such.

2027-01-01, cross-check fix item PDF-16 (the two languages of an amendment sheet; `pdftext-0.10`), on branch
`fix/pdf-amendment-columns` into `pdf-series-2`. No request to any site. Where a Dutch and a French heading stand at different
heights, no line has words in both columns, and both were stored as one block ("VERANTWOORDING / JUSTIFICATION", 56K0674004
p. 3). Now the gutter between the two languages of a page holds there too, the same figures on both sides of the rule between the languages are two tables (each begins with
its label; a table across the page has a label at both ends and stays one, also with the same amount for every year), and a
justified sentence printed under several headings counts once as evidence for a column. Of 91 amendment sheets, 19 with such a
fault and 72 without, 12 pages on 12 sheets are stored otherwise than after PDF-15. Of the 15 amendments the plan names, one reads that did not: 56K1378029 no. 8. The
other 14 were read before, since the amendment reader had learned to part the mixed blocks: 56K0913002 no. 15 since
`amendments-0.4`; 56K0785003 nos. 3 and 5 and 56K1205002 no. 2 since 0.6; 56K0318003 no. 16, 56K0671002 no. 3, 56K0674004 no. 5,
56K1083002 no. 2, 56K1112002 no. 11, 56K1379005 no. 32, 56K1480006 no. 17, 56K1536002 no. 8, 56K1405009 no. 76 and 56K1405010
no. 109 since 0.7. None of the 15 stays unread. In the last two the table of years and amounts is now one for each language. No
amendment of the 91 sheets that was read is lost (689, of which 7 are not read, before 8, for reasons that are not the columns
of the page). On the 1,508 pages of bills and reports five are stored otherwise, each nearer to the page, and every count
of the check is the same. A first form of the rule took each gutter between words of two languages; it changed 139 pages, on
many of which the figures of a bilingual table were torn from their rows. Lines that show a second gutter are now no evidence.
Known limits, each without a real page so far: lines that alternate between the left and the right without sharing a height are
taken as two columns, and a form whose rows are equal and have four or more cells at even distances is read without columns.

2027-01-01, cross-check fix item PDF-17 (rows and words told by their own type; `pdftext-0.10`), on branch
`fix/pdf-baselines` into `pdf-series-2`. No request to any site. Some tables were stored letter by letter ("R a m i n g v
a n", 56K1736001 p. 23): 786 such lines on 64 of 1,509 pages, none now; in 56K0714003, 56K0714006 and 56K0714009, read
whole (947 pages), 5,252 lines, none now, and every letter is still there. The cause in most of them is not loose setting:
41 of the 64 pages hold tables printed sideways in type of 4 to 6 points, their rows less than 3 points apart from cell to
cell, and letters within 3 points of each other were taken for one row, so that letters of rows up to 11 points apart were
sorted into one. The other 23 are upright: slides and small tables with the same fault, and some lines set loose or with
their spaces printed out of place. Besides the 385 rows mixed so, 229 on 62 pages were mixed without falling into single
letters. Now a letter belongs to the row whose top or foot it shares, within a share of its type's height; a word ends
where the white is wider than that between the letters around it, so that letter-spaced words ("begroting van de",
56K1751001 p. 76) and words set tight are read whole; and words of one size on two baselines do not mix in one phrase
(56K1144001 p. 26). On the 1,509 pages, each read from the same letters with the code of PDF-16 and with this one, the
wrong word spaces fell from 9,982 on 183 pages to 52 on 27, the lines PDFium does not have from 559 on 298 to 490 on 269,
the lines cut too often from 520 to 506; the letters are the same. Pages with nothing counted: 1,094 instead of 1,021, and
none that agreed disagrees. On the pages that agreed, 24 change, in their spaces alone. An independent review found two
words joined where the spacing changes within a line (56K1379001 p. 186) and a cell torn from its row (56K0530004 p. 40);
both are mended and have tests. Raised and lowered signs keep their place: of the 1,547 small letters beside a taller one
that the pages print, 1,488 stand in its word (1,479 before). Of the words stored before, 22 on 12 pages are now in two
rows; most of them had mixed two printed rows ("D1N0E", 56K0659001 p. 32). On nine pages one item more differs than
before, and on one page two; most were unreadable single letters, which the check could not find wrong, and are words now.
On the 91 amendment sheets every amendment is read or not as before, and one word is mended ("geboor teverlof", 56K1405010
no. 91). Not solved: the raised number of two words on slides (56K1787001 pp. 10 and 13), which stands on a line of its
own; the labels of a chart stored in one line with the text beside it (the same p. 13); joined words in a few justified
lines where the printed space is as narrow as the white between letters ("quesoit", 56K1590001 p. 25), and lines where two
printings lie over each other (56K0716001 p. 14). Charts and slides are read by the same rules and not named as such; no
feature of a page that tells them was looked for.

2027-01-01, cross-check fix item PDF-18 (the language of a column; `pdftext-0.10`, `text-rules-0.4`), on branch
`fix/pdf-column-language` into `pdf-series-2`. No request to any site. A column took one language when at least 80 % of
its confidently read text was in it; a French column that quotes Dutch articles at length (56K1930001 p. 146, 56K1672001
p. 55), or one of article numbers, had none, and its article headings count in both versions. Such a column now takes the
language that the other column and the nearest told pages give it, at most three pages before and after, where they agree
and the page's own words bear it out; where only one of the two sides speaks, the column must hold words of that language.
No side is taken to be Dutch or French, and a text with one language in both columns keeps it. Text in the other language
takes the column's only where it is a quotation, that is, where it also stands in the other column, or where only a name,
words in quotation marks or letters set apart tell that language ("N° 6 de M. Van Quickenborne", 56K0369003 p. 6); other
such text, as in a table of one language that crosses both columns (56K1864001 p. 9), keeps its own reading. Replayed over
the stored blocks (`pdftext-0.9`, which does not say which text is turned) of all 4,113 documents: 5,813 blocks on 1,577
pages of 421 documents change; 473 article headings gain a language and 3,890 still have none. Of these 2,313 stand over
no running text, most of them references in tables that set the articles of a directive beside those of a bill. 1,577 have
a next block of 60 characters or more in their column: 1,455 on pages with one column, which this rule does not touch, 111
on pages with two and 11 on pages with more; in a sample of 30 of them seven were articles, and the rest headings in notes
on a bill or entries of lists. The language was also hidden in one column of each page that tells both, and asked of the
pages beside it: where both sides spoke 123,632 answers were right and 49 wrong, where one spoke 15,886 and 150; the rule
asks more of a page than this test does. In 25 of the 49 the pages beside are right: a long quotation had given its
language to the whole column, so that French paragraphs were stored as Dutch or the reverse (56K0913001 p. 68); they are
corrected. The other 24 pages keep what their own text tells. The "er" of "1er" no longer counts as a Dutch word: 814
stored blocks of the text read otherwise by their own words, nearly all of them for letters after a figure, the rest for
letters after an underscore, as in web addresses. An independent review found tables that an earlier form of the rule had
put under the wrong language, which the check by words did not see (56K1864001, 56K1839001, 56K0225001, 56K1591001,
56K0743008); all are mended and the cases have tests. A second review found no wrong label in 160 changed blocks picked at
random, but blocks left in the wrong language by a name or a quotation; 41 such blocks are mended, and three changed pages
that the check by words called wrong although they are right (56K1545001 p. 30, 56K1715001 p. 39, 56K1921005 p. 12): one
sentence of its own over a long quotation was too little for it. The check now leaves out a quotation printed in both
columns as soon as the column holds one word of its language besides; over all 88,221 stored pages with text those three
findings go and no other changes, and it contradicts none of the changed pages. Not solved: pages whose two columns each
hold both languages crosswise (56K1127006 p. 7, 56K1785006 p. 4), two English quotations in a Dutch column, stored as
French before and as Dutch now (56K0065001 p. 7), a few blocks that keep a wrong language (names with a small "van",
56K1347002 p. 9; a list of stations, 56K0694001 p. 12; lines that mix two languages, 56K1419001 p. 1, 56K1721005 p. 1;
English, 56K1450001 p. 10), a column stored in the wrong language that holds nothing but text printed in both columns and
a name such as "La Louvière", which the check by words would pass (none is known), headings in one column over text, and
columns with no told page within three pages (56K0909001 p. 318).

2026-12-31, cross-check fix item CNT-2 (what is the same paragraph, the same article, and moved; `diff-0.5`, `summary-0.5`),
on branch `fix/moved-and-noted`. No request to any site. `build_change_summary 56`, `read_discussion 56` and `cross_check 56
--check change-counts` on a copy of the work database. Over all dossiers of legislature 56 and both languages: 99 paragraphs
are now marked as moved; 1,557 are counted as removed (1,949 before) and 4,671 as added (5,158 before). There are fewer
paragraphs in all, because the number of a division is one paragraph with its title. Of the reworded, moved and removed
paragraphs 8,654 of 10,233 Dutch and 8,375 of 9,934 French ones have a passage of the documents shown beside them.
Partners: in the texts without earlier notes, 2,149 paragraphs with a printed former number are compared with the paragraph
that bore it. 17 are shown as added because the former article was divided ("vroeger art. 3 partim") or named twice and its
first part has the partner, and one, 56K1537 in Dutch, prints "HOOFDSTUK 5 (VROEGER HOOFDSTUK 5)" for the former chapter 4. An independent review read the 99 moved paragraphs: about five are stock phrases or list items of
another article, a limit of the rule. It found headings whose note was read but which were not joined to their text, and
paragraphs that lost their article after a quoted division heading; both are corrected, with tests. The slowest comparison
takes 2.5 seconds; 1,500 nearly identical paragraphs on each side, which no stored text has, took 37. The check's second count
still follows its old definitions (364 agree, 214 within tolerance, 10 disagree) until CNT-3.

2026-12-31, cross-check fix item CNT-3 (the check's own count of changed paragraphs; `second-count-0.2`, `counts-rules-0.3`),
on branch `fix/second-count`. No request to any site. The second count follows the definitions of the comparison and shares
none of its code: it cuts the stored lines into paragraphs, reads headings and notes, measures and pairs by procedures of its
own, and there is no tolerance; the paragraphs themselves are compared too. `cross_check 56 --check change-counts` on a copy of the work database, 588 comparisons: all
agree (364 agreed, 214 were within the tolerance and 10 disagreed with the former second count; 397, 161 and 30 before CNT-1).
While it was written it found one fault of its own, French notes in the plural ("anciens art. 16 et 17"), and none of the comparison. On 1,500
random texts the two differ in 3 (an independent review: 8 of 4,500), each time in what has moved, where several pairings are equally good. That review planted 17 faults in a copy of the
comparison: 15 made the check disagree, in 2 to 510 comparisons; two (division numbers with "bis", moved paragraphs giving way)
change nothing in the stored texts and are held by tests alone. It also found that the comparison reads the reference "Artikel
15/10bis van dezelfde wet" as a heading; no paragraph of the stored texts is concerned, and it is left to the next version of
the comparison (CNT-4). What agreement does not
show: both start from the stored text. In 15 of the 588 comparisons the plan names an error in that text (footnotes stored
as paragraphs, paragraphs cut by a page, words or columns read wrongly); these now agree on the same wrong paragraphs, and only
the items about the stored text (PDF-17, PDF-18, CNT-4) can correct them.

2026-12-31, cross-check fix item AMD-6 (one role in both languages, tables, what was left out; `amendments-0.8`,
`signatories-0.3`), on branch `fix/roles-tables-notes`. No request to any site. A comparison of 75 amendments with the
printed page had found 67 right, 2 wrong and 6 doubtful. On all 804 stored sheets before and after: 5,937 amendments
read and 27 not, as before; the parts of 72 differ. In 17 a passage was proposed wording in one language and instruction
in the other: the page of each was opened, and both columns now have the same role. One more, 56K1315003 no. 1, prints
two different changes in the two languages and has a note that says so. In 53 a note at the foot of the page (108
paragraphs) stood among the justification in one language or both. In 2 the header row and some cells of a table did
(56K0963028 no. 76, 56K0963031 no. 19). The 25 amendments gained by AMD-4 that nobody had compared were compared with
all their 138 pages: 24 right; in 56K1508003 no. 12 a footnote was justification, which led to the rule on small
letters. `incomplete` is true for 60 amendments: the 27 not read and 33 read without a table or an annex. The checks are
as before: amendment-numbers 802 agree, 2 where the sources differ; sheet-signatories 756 agree, 42 where the sources
differ, 6 not comparable. Among the 177 persons of the register no two names are within two letters of each other and
one pair is within four, so the stricter rule for the nearest name takes no hint away today (17 of the 20 names nobody
has keep theirs). An independent review compared every stored line with the parts: no text is lost or in the wrong
language. Not settled: 99 instructions still end on quoted words behind a colon in the running line, alike in both
languages; some are new wording, some words to delete, and telling them apart needs a rule of its own. A centred title
directly over a table would be left out with it (no case in the stored sheets).

2026-12-31, cross-check fix item BND-6b (versions in other kinds of main document; `stagefinder-0.5`, `article-run-0.4`,
`alignment-0.6`, `bounds-rules-0.5`), on branch `fix/version-kinds`. No request to any site. Rebuilt on a copy of the work
database: `find_versions 56`, `build_change_summary 56`, `read_discussion 56` and `cross_check 56`. Of the 1,240 version
documents 770 agreed, none disagreed and 470 could not be compared before; 793, 0 and 447 after, and no row that agreed has
changed. Of the 447, 396 only point to another text, 23 have an amended first or last article, 17 point to a document in
which no version was found, 5 point to another text without naming one, 3 are rewritten resolutions, 2 are reports of
hearings without a text, and 1 holds some articles and prints none. 1,210 versions are stored (1,170 before), and 612
comparisons are counted (588 before), all with the same counts in both ways.

Of the 2,798 main and adopted documents 2,560 now hold a located text (2,454 before); none lost one. In 28 documents, the first
and last paragraph were looked at on the printed page, in both languages, and all were right. Four texts located before got another
last paragraph: a date and names left out (56K1364001), and a last French paragraph that is printed behind the Dutch date
taken in (56K1112001, 56K1341001, 56K1577001); 56K1265001, newly located, has the same form. These four last
paragraphs of the French text were read in the stored text, not on the page. The check first disagreed
with six of the new versions, and was wrong in five: the methods took the tables of four budgets for text, and the second of two
proposals in 56K1634001 for the first. In the sixth, 56K0853007, it was wrong about the tables and right that the heading of the
part above article 1 belongs to the text. The rules were corrected, not the rows: tables are told by the share of figures (0.21 and more
behind the ten budgets and accounts; 0.12 and less where articles go on, but up to 0.19 behind other annexes: see BND-8), and an explanatory text behind a signed proposal
introduces another one.

Known limits: "Algemene bepaling" above article 1 of 56K1481001, a title without a number, stays outside the version. A
declaration to revise the Constitution is not read (13 documents, 8 of them one sentence without an article). The date in one
language stays inside the stored range where a paragraph of the other follows it; it is left out where the text is read by language.
A signature with a missing bracket or another mark is not recognised as one (corrected in BND-7). An independent review of the change
found the lost French paragraph, a table inside an article that would have ended the text, and three tests that proved nothing; each is corrected.

2027-01-01, cross-check fix item BND-7 (where each language ends, and what the agreement on the last paragraph rests on;
`stagefinder-0.6`, `article-run-0.5`, `alignment-0.7`, `bounds-rules-0.6`), on branch `fix/one-date-inside`. No request to any
site. Rebuilt on a copy of the work database with the commands of BND-6b. Of the 1,240 version documents 793 agreed, none
disagreed and 447 could not be compared before; 794, 0 and 446 after. **In 96 of the 794 no second method confirms the last
paragraph**, and the row, the dossier page, the checks page and the command say so: in 94 the document prints no closing line and
no other document of the dossier ends with the same paragraph, so every method only takes the last paragraph of the document for the end; in 2
(56K1531004, 56K1531007) every method stops at the same heading of an annex. Another document that only holds the words, and goes
on behind them, is no confirmation.

2027-01-01, cross-check fix item BND-8 (forms that could give a wrong end without a sign; `stagefinder-0.7`,
`article-run-0.6`, `alignment-0.8`, `bookmarks-0.3`, `request-run-0.1`, `bounds-rules-0.7`). Altered copies of real
documents showed where the finder and the check could both take a wrong last paragraph and agree: a report heading in
small letters, names printed without a party, an annex heading or a dated list inside the text, and a second proposal
behind the first. The finder now refuses or stops right in these forms, and the check has a method of its own for the
text a committee report repeats: the run of its recitals and requests. Another document confirms an end only when it
prints a mark of its own there (a closing line, a heading or the end of the document); the row names that document.
- All 2,798 documents the finder was run on keep the version they had. On a copy of legislature 56, 1,240 documents
  compared: 798 agree, 0 disagree, 442 cannot be compared (before: 794, 0, 446). The four new ones are the committee
  reports 56K0742001, 56K1232001, 56K1315001 and 56K1514001.
- 132 of the 798 say that no second method confirms the last paragraph (before: 96). The number is higher because two
  adopted texts that end alike, neither with a mark, no longer confirm each other.
- Changed paragraphs: 612 of 612 comparisons agree, as before.
- Two rounds of independent review and a last look; what they found is corrected. Each rule was broken once in a copy of
  the code to see that a test notices. The last correction (a numbered paragraph behind a request with sub-requests) was
  reviewed after the merge.
Known limits, all on altered copies, no real document found: two dates and a name without a party at the foot of a page
cut a text whose last article goes on overleaf, and the check agrees. A misread year, or names of several signatories
joined in one line, leave the dates and names in the text; the row then disagrees or stays without an answer. Read once
more by an independent reviewer after the merge: in a report, a page number between the last request and a numbered
paragraph behind it makes finder and check both take that paragraph, and a request in the middle of a list that ends in
"etc." ends the check's run there (the row disagrees or stays without an answer). The four real reports are right.

2027-01-01, the About page and the order of a first deployment. `/about/`, linked in the footer, says once that this is a
trial version, not an official site, with errors in its texts; no other page, file, feed or JSON answer says it. The
page also tells what the site does, where its data comes from and where to report an error, and names `SITE_CONTACT`
when it is set. An unknown address gets a page of the site with links to the dossiers and the search, instead of the
framework's bare text. Looked at in a browser with the launch data, wide and at 375 pixels, light and dark: nothing is wider than the
screen. The guide (`docs/DEPLOYMENT.md`) now starts the database only, loads and checks the data, and opens the
site in its last step, after the owner's yes; before, step 4 opened an empty site. GitHub's checks run the closed start
on the production stack. The move of the data was rehearsed on 1 January 2027 with a copy of the whole database built
with the code of main at `835043f`: written in 459 s, loaded into a PostgreSQL 16.2 on a laptop in an hour, indexed for
the search in 625 s. All 2,258,082 rows are the same there, apart from times cut to milliseconds; the smoke test passed in
public mode behind TLS, and `deploy_check` refused only for the missing refresh and the missing check-in address. From
a slow hard disk a search took up to 71 s, from memory mostly under a second. Known limit: the 10 texts of the two sample
dossiers of legislature 55 are still those of the first text reader (`pdftext-0.1`). Not run: the steps on a server, and
loading real data into a container.

Nine versions have another last paragraph, because a date and names were shown as text: 56K0040001, 56K0160001, 56K0162001,
56K0224001, 56K0599001, 56K1120001, 56K1663001 and 56K1752001 print one name with a bracket missing or a "#" behind it, and 56K1321001 a
comma behind the date. Their first and last paragraphs were looked at on the printed page in both languages, and are right; so are
those of 56K0272001, 56K1112001, 56K1265001, 56K1341001 and 56K1577001. In 56K0272001 the stored range holds the Dutch dating
line, because the Dutch column is stored before the French one; the text, the comparison and the counts leave it out, and the row now names it.

The end is now compared in each language: in 311 rows with a closing line, none differs. For 56K1378037 and 56K1751001 only
one language has a run of articles closed by a dating line, and the row says so. 56K1536001 prints article 10 behind article 7, a reason of its own. 56K1620001 prints
"22 juni 206." as its date; read as a dating line, it makes the document comparable, and it agrees.

Known limits: a signature where every name is misprinted, or a single misprinted one, is not recognised. An independent review found
that the first count (69) was too low, that a rule for the misprinted year never met a real document, and rules no test covered; each is corrected.

2027-01-01, cross-check fix item PDF-19 (footnotes; `pdftext-0.10`, `text-rules-0.4`, `document-4`), on branch
`feature/pdf-footnotes` into `pdf-series-2`. No request to any site. A note at the foot of a column was a paragraph like
any other. It now has the role `footnote`. What tells it is the line above it: a drawn horizontal line of 40 points to two
fifths of the page's width, which touches no other line and begins where the text under it begins, and under it a number
set smaller than the word behind it, or a sign ("*", "‡", "(4)") in smaller type than the text above. Notes that run on
from the page before open with neither: they are told by the same line, in the same place and length, over type as small
as that of the notes before. Everything that begins under that line in its column is then a note, also where the numbers
stand in a column of their own. Read again from 1,509 stored pages: 1,249 blocks on 267 pages of 83 documents get the
role; their text, place, language and every count of the check are the same as before. Every marked block that looks like
an article, an entry of a list or a row of a table was read: all are parts of notes, such as a note that quotes the
definitions of a law (56K1244001 p. 109). Of 396 numbered notes 390 have their number in the text of the same page. An
independent review found what these pages do not show: notes that run on (56K0963005 p. 60), a number that touches its
word ("3Article 6", 56K0597001 p. 84) or stands in brackets or above its note, and a phrase underlined at the edge of the
column that took the notes from their own line (56K1754001 p. 286). Each is mended; on the 775 pages of 425 documents that
were read for the review 74 more pages have their notes and none lost any. Of 400 further pages with such a line, picked
at random from 343 documents, 181 are marked, and what each opens with is a note; on the other 219 no number or sign of a
note stands under the line. A plain number in the type of its note is not taken for a mark: 46 covers set their date ("25
juillet 2024") under such a line. In 90 documents picked at random (1,934 pages) no note stood without the line; the small
numbers without one were all figures of charts. The plan's second way, smaller type without a line, was therefore not
built. Every reader of the stored text takes a note as it did before, the amendments and the versions too: 117 whole
documents (1,896 pages, 1,851 blocks of notes) were read by the code before this item and by this one, and the 436
amendments on 52 sheets and the versions of 5 adopted and 60 main documents are the same in every one; in 10 of them the
version itself holds notes. A later item decides what the counts do with notes. The page of a document prints notes
smaller, and its XML names them. Not solved: a sign in the type of the text above, as "* Strike out what does not apply."
on the forms of a treaty (56K1685001 p. 116), a number in the type of its note (56K1401005 p. 129), and notes of turned
pages, which were not looked for.

2027-01-01, cross-check fix item CNT-4 (counts without notes, paragraphs cut by a page; `diff-0.6`, `summary-0.6`,
`second-count-0.3`, `counts-rules-0.4`), on branch `fix/count-footnotes` into `pdf-series-2`. No request to any site. A note at
the foot of a page is no paragraph of a version, the number that calls one is shown raised and not compared, and a paragraph cut by a
page is one. Both counts do this, each in its own code but by the same definitions, so their agreement does not show that the
definitions are right; what does is the printed page and the other versions of a bill. On 12 dossiers read again with a trial
version of the reader (24 comparisons, among them the plan's cases) both give the same paragraphs and the same counts. In the
versions of 307 dossiers a reviewer compared the joins at a page with how another version prints the same words: 186 joins are
confirmed, 69 have no such witness and read as right, none is contradicted. The last rules (quoted words at the foot of a page that go
on in lower case; calls behind "’", a French "»", a date with a comma and the number of an act) were opened on the printed page
wherever they change something in the texts looked at: 7 joins in 6 dossiers (such as 56K0654005 p. 8 to 9) are each one
sentence, and 24 numbers in 3 documents (such as 56K1780001 p. 137) are each printed raised; those 24 stand in advices and, two of
them, in an explanatory memorandum, all outside the versions compared. A number that may belong to the text stays in it and is compared ("artikel 20112", "NIS2" beside a call hidden in
"2022/25552"); the first stands in stored texts, the second is made up and was not met there. Not solved: a
call hidden in an act of three figures ("2016/6791") is not seen, so a number that belongs to another word of the page ("categorie2") is then
taken for the call, by both counts alike; no such page was found, as far as the text can tell; a duration
written with a mark ("5’30") loses its second figure when a note of the page has that number; in 56K1488005 the French "100 mm de Hg" is joined to "Exclusion aussi
longtemps" on the next page, which is a paragraph of its own; "(EU)" and a number on the next page are not joined; a list mark in lower case ("c)") behind
"of" or "et" is joined to the item above, on one page as over two, as before.
Measured on 2027-01-02 over the whole legislature, on one copy of the texts read by `pdftext-0.10` with the code before (7d5cd40) and
after (f12f88a): the finder gives the same 1,204 versions with the same start and end and the same 309,707 stored blocks (both languages), of which the
comparison now leaves 209 out as notes, in 9 versions of 5 dossiers (a note printed again in a later document counts again). In the 738 comparisons (369 dossiers, two languages), before and after: unchanged 48,016 and
48,121, reworded 18,796 and 18,643 (of them renumbered only 2,233 and 2,244), moved 99 and 77, removed 1,560 and 1,346, added 4,697
and 4,505. The counts of 185 comparisons change, 175 by joins at a page only and 10 also by notes and the numbers that call
them; none changes for another reason, and in none do reworded, moved, removed and added together rise (one of them alone can: 56K1360 in Dutch,
removed 16 and 17). Of the 381 joins that are new in the first and last versions, 292 are confirmed by another document that holds a
version of the bill and prints the words in one block. The other 89
were all opened on the printed page: 88 are one paragraph each, and one is the wrong join in 56K1488005 named above. The joins of the plan's cases were
opened too (56K0129, 0587, 1158, 1360, 1695, 1897) and are right; in the 5 dossiers with notes the French and the Dutch version now have equally many
stored blocks, which 4 of them had not before. Not measured here: what the check says on these texts (`cross_check 56 --check
change-counts`), joins in the versions between the first and the last, and paragraphs cut by a page that are still not joined.

2027-01-01, cross-check fix item AMD-5 (notes at the foot of a page in amendments), on branch `fix/amendment-footnotes` into
`pdf-series-2`. No request to any site, no change of the program: on the sheets read, the reader of amendments (`amendments-0.8`)
already takes every note that the PDF reader stores as one (PDF-19) for a footnote, by rules of its own. Read again with `pdftext-0.10`: 515 of the 804 stored
sheets, picked because their older stored text holds small type low on a page or a number in front of it. On them stand 3,712
amendments, 17 of them not read, and 56 sheets have such notes. The amendments hold 223 blocks of notes, all as footnotes and
none as an instruction, a proposed wording or a justification. 222 more blocks hold only the numbers of notes, and 146 stand on
pages without text of an amendment, such as an advice, or of an amendment that was not read. A rule that takes the stored role alone was written and compared: it
changed no text, role or signature, only the place of the notes among the parts of 40 amendments, so it was dropped. The plan's
seven cases were opened on the printed page; their notes stand as footnotes in both languages: 56K0129002 nos. 10 and 21, 56K0326002 no. 1,
56K1588004 no. 16, 56K0043002 no. 2, 56K0054002 nos. 1 and 2. A test reads such pages from the PDF to the amendment. Not solved:
where notes print their numbers in a column of their own, 189 of the 222 numbers, on 19 sheets, are in no amendment and nothing says so,
and several notes can stand as one (56K0043002 no. 2: three in French on p. 5); the words of the notes are all kept. Also,
the reader tells a note by its number in the text above it; where a sheet prints none, the note can still stand in the running text (14 of the
223 blocks when the numbers are taken out of the stored text for trial). The number itself stays in the wording ("EU2"). The
other 289 sheets were not read again.

2027-01-02, cross-check fix item AMD-8 (the numbers of notes that stand in a column of their own; `amendments-0.10`), on branch
`fix/note-numbers` into `pdf-series-2`. No request to any site. A number was joined to its note only where a page prints as many
numbers as paragraphs of notes, and was lost otherwise. It is put now before the line it stands level with; where its place
shows no note, or the line opens with the same number, it stays visible as a footnote of its own. Read before and after: all 804
sheets with text of legislature 56. The notes of 22 amendments change, by their numbers alone; no other part of any amendment
does. On the 37 sheets that print numbers apart, 222 of the 222 numbers beside notes of amendments stand before their note, and
59 stand in texts printed behind the amendments, which are not read. Not solved: notes of one line each whose numbers are stored
as one block read as a table, and the amendment says that it was left out; no sheet of legislature 56 prints this.

2027-01-02, cross-check fix item AMD-7 (the names of an amendment that is not read; `amendments-0.9`), on branch
`fix/names-of-refused-amendments` into `pdf-series-2`. No request to any site. The reader emptied the names of every amendment it
did not read, also when the reason was one quotation mark. It keeps them now when the reason concerns the wording alone and no
line that was not read may be a name or begin another amendment. Read before and after: all 804 sheets with text of legislature
56, 5,964 amendments. 26 were not read, now 24: 56K0956002 no. 1 and 56K1280045 no. 84 open with "De volgende wijzigingen
aanbrengen:" and no target line, and each of their changes says what it changes. 19 of the 24 have their names now; nothing
else changed in any amendment. All 26 were opened on the printed page: the names kept are the ones printed there, on every one.
Five still have none although the page prints them, because the reason leaves a doubt: 56K0743003 no. 48 and 56K1435005 no. 31
(the two headings print different numbers), 56K0963007 no. 12, 56K1269002 no. 7 and 56K1405010 no. 100 (a second target or
justification heading). The check of the signatures, computed by its own code on both readings: 756 agree, 42 sources differ, 6
not compared; now 759, 44 and 1. No sheet that agreed changed. 56K0125004, 56K0502004 and 56K0714007 agree now. 56K0651002
differs: the sheet prints "Christophe D’Haese (N-VA)", the register has Christoph D'Haese. 56K1280045 differs: Natalie Eggermont
signs no. 84 (p. 92), and the dossier page does not list them. Not compared: 56K0990004, whose page lists no author. Nothing was
corrected in a source. Not run: `import_amendments` and `match_names` on a stored database; the results above were held in memory.

2027-01-02, cross-check fix item HDG-2 (a sign that draws nothing inside a heading; `heading-count-0.4`), on branch
`fix/heading-count-columns` into `pdf-series-2`. No request to any site. Since `pdfium-text-0.3` the second reading writes U+FFFC
for a glyph that draws nothing and has no declared text. The count of headings did not know that sign and missed seven
headings on six sheets that had agreed before. The seven were opened on the printed page and are complete there.
The sign is left out now, or read as a space where the line is no heading without it. `cross_check`'s own code over all 804
sheets with text, before and after: 796 agree, 6 disagree, 2 sources differ; now 802, 0 and 2, and no sheet got worse. The two
are 56K0743003 and 56K1435005, where the sheet prints another number in French beside one heading. Five stored rows quote a
heading with the sign in it (56K0743003, 56K1113003, 56K1550002, 56K1907002, 56K1912005) until the check is run again. The
other checks that read the PDF a second time were searched for the same gap: none fails on the sign. Not solved: a line with a
raised letter that PDFium gives only as this sign is skipped by the check of word spaces (56K1244003 p. 48, 56K1244006 p. 36,
56K1402003 p. 6).

2027-01-01, what search engines are told. `SEARCH_ENGINES` is off by default: every answer, files and unknown addresses included,
carries `X-Robots-Tag: noindex`, and `robots.txt` blocks nothing so that the header is read. The owner switches it on when the
trial ends (`docs/DEPLOYMENT.md`, "Letting search engines in"); `deploy_check` prints a note until then. With it on there are a
sitemap of the dossiers' main pages and one main address per page; search results, filtered lists, the report form and the pages
of one change stay out. The title of a dossier's pages starts with the bill instead of the code. Of the 1,963 stored titles, cut
plainly at 70 characters, 647 would share theirs with another dossier, because most begin with the name of the law they change;
keeping the stated purpose leaves 189, which the code behind the title tells apart. `tests/test_findable.py`; not run: a real
server, and nothing was submitted to a search engine.

2027-01-01, the name of the site. "Parliament Git" became "Belgian Law Diff" in the page header, titles, feeds, references, the
data licence and the review desk. Keys of references and names of CSV files now begin with `belgianlawdiff-`, and both User-Agents
(requests to the Chamber, the check-in) carry the new name; there is no alias for the old ones. In the launch data the old name
stands only in the format mark of the two releases, which stays. The full test suite ran on GitHub only.

2027-01-02, pages fit a phone. Measured in Chrome on the launch data, 375 pixels wide, before: a dossier and a comparison 685
pixels wide, a document 835, members 656, search 442, downloads 407. After: no page type is wider than the screen at 1280, 640,
375 and 320 pixels. Tables that need more room (members, a member's documents, the overview of a legislature, cross-checks,
releases) scroll in a box with a name, reachable with the keyboard, with a shadow at the edge where columns are hidden. The
table of change counts has one line per count and one column per language. Not tested on a real phone, in Firefox or Safari,
or with a screen reader.

2027-01-02, small faults of the interface. The explanation of a change links back to its place in the text, with and without
scripts (Chrome, 375 pixels: the page returns to the same scroll position). When other versions are chosen, one status line is
announced instead of the whole comparison, and the explanation of the former comparison is cleared. A gap stands between a
removed and an added word. "Select any marked word" shows only where words are marked. Every page starts with a link past the
header, a comparison also with one to the text. Tick boxes and radio buttons are 24 pixels. Not tried with a screen reader.

2027-01-02, the order of the pages. A comparison shows the title of the bill, the choice of versions, the warning and the text;
the explanations follow under "About this comparison", with no wording removed. Measured in Chrome on dossier 56K1333: the text
starts at 734 pixels on a screen 1,280 wide (before: about 1,790) and at 1,279 on one 375 wide (before: 4,185). Versions found
by software, text that could not be read and program methods that do not agree on every version are said above the text. The title of the bill heads
every view of a dossier. On the start page the search has its own heading and the filter stands above its list.

2027-01-02, the look. The Chamber's own words (titles, compared text, documents, amendments, quotations) stand in a serif
typeface of the reader's device, the words of this site in the typeface of the system; no font is loaded. The header lines up
with the page. Checked in Chrome: every page type fits at 1280, 640, 375 and 320 pixels, and on 13 pages, light and dark, no text is
under a contrast of 4.5 to 1. With this look the compared text of dossier 56K1333 starts at 745 pixels (1,280 wide) and 1,313 (375 wide).

2027-01-02, the four changes of the interface brought into the branch that reads the PDFs again. Two templates were changed on
both sides: the order of the pages is that of the interface, the sentences on footnotes are those of this branch, because footnotes
the software recognised are left out of a comparison here. The full test suite passes (2,332 tests, 38 skipped). Rendered with the
stored data at 320 pixels wide: a comparison with every fold open, two lists of amendments, one with the names of amendments
that are not read, and the page about the site are no wider than the screen.

2027-01-02, sentences on page breaks. The pages said that a paragraph cut by a page break is one; they now say that it is one where
the software can tell that it goes on, and name the other case among what is still shown or counted as a change. Also corrected: which
two figures the page of a legislature gives, moved paragraphs in the list for checking by hand, and notes at the foot of a page in
an older frozen release. Wording only: no rule and no count changes. How many cut paragraphs are still not joined is not measured.
