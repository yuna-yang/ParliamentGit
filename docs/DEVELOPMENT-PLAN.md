# Parliament Git — development plan

Draft 1 · 24 December 2026, section 7 added 25 December 2026 · replaces nothing: the product design stays in `Who-Wrote-the-Law.md` (Belgium, two cases, reader experience, data model). This plan answers three questions that document left open: **which country, what is the real gap, and in what order to build**.

Evidence labels: **probed** = fetched live on 2026-12-24 and re-checked by a second agent; **documented** = read in official documentation; **second-hand** = search snippet or a summary, not opened. 

---

## 1. Decision: the Belgian federal parliament only

**Scope, confirmed by the owner on 24 December 2026: this project covers the Belgian federal parliament only. Denmark is dropped, not postponed.** The comparison below is kept as the record of why Belgium was chosen; nothing in it is planned work.

### 1.1 What each country actually offers (checked)

| Question for a "git for a bill" | Belgium (Chamber, dekamer.be) | Denmark (Folketinget oda.ft.dk + retsinformation.dk) |
|---|---|---|
| Official API or bulk data | **None.** HTML and PDF only. The Chamber's "open data" site is still the 2016 concept page and has no bill, amendment or vote endpoints (probed). | **Yes, real.** OData API with bills, process steps, documents, votes, members; updated daily (probed, newest record 2026-12-23). 5,398 bills, 100,491 cases, ~1.9 M individual vote rows. |
| Bill text versions | Each version is a separate numbered PDF (`55K3719001…005`), listed with date, type and authors on one dossier page (probed). | Versions exist as process steps ("as introduced", "report", "as adopted") with PDF files. No XML of bill text (probed). |
| Amendments | Separate numbered documents; **authors, party and filing date are on the dossier page**; the article they target is only in the PDF/debate text (probed). | Separate steps, one PDF each; **proposer only in the title text**, no actor link, no target (probed). |
| Individual votes | Roll-call lists of member names inside plenary-report HTML (Word-exported); no member IDs (probed). Hand votes have no ballots. | **Strong:** one row per member per vote, with party, structured (probed). Trap: when a bill is split (L 31 → L 31 A/B) the votes sit on the child case. |
| Final law and link back to the bill | Dossier page prints law date, Official Gazette date and number; the law's consolidated page (Justel) prints the Chamber document number and links to the dossier (probed). Both are HTML; no XML. | Retsinformation serves every law and consolidated version as **XML (LexDania 2.1)** at a stable `eli` URL (probed). The law XML does **not** name its bill; the join goes through the bill's law number + year, and law numbers repeat across years (probed trap). |
| Fetching the documents | PDFs download freely; robots.txt allows crawling with a 5-second delay (probed). | **`www.ft.dk` answers plain scripted requests with 403 (Cloudflare challenge)** — the bill PDFs sit there (probed, re-confirmed twice). Needs a browser-class client or an arrangement with Folketinget. |
| Licence / re-use | Official acts carry **no copyright** (Chamber FAQ, read by the research agent); the website itself may not be copied. Not an open licence, but clear. | Terms **not read** — the accept page is a stub and the terms sit behind Cloudflare. Second-hand: documents may be excluded from the open-data grant; Folketinget may close access without notice. **Unverified. Decisive for a product built on the PDFs.** |
| Stability | Dossier/PDF/plenary URL schemes unchanged since ≥2005 (Wayback); site migrated in 2023; Senate site blocks scripts. | API live and fresh, but no version number, no SLA, no changelog; retsinformation's REST guide link is dead and its swagger changelog stops in April 2023. |
| Language the developer must QA | Dutch + French. | Danish only. |

### 1.2 Why Belgium wins *today*

1. **The text layer — the core of "git" — is legally and technically reachable in Belgium and not (yet) in Denmark.** Denmark's better metadata does not help if the bill PDFs cannot be fetched by a script and their re-use terms are unread.
2. **Both countries need the same hard part built by you:** PDF text extraction, article alignment, amendment targets. Denmark's API saves the *votes and process* layer; it does not save the *diff* layer. Nobody in either country has built that (see §2).
3. Fit: `Who-Wrote-the-Law.md` is Belgium-specific and two cases were already researched (55K3719 and 55K3469).
4. Belgium's weakness is **scraping effort and fragility**, which can be contained by snapshotting every source immutably and failing loudly on layout drift (built in work item 1).

### 1.3 Why Denmark is still attractive (and what would flip the choice)

- Denmark has the **best machine-readable law texts** (XML with full consolidated history, ELI URIs) and the **best vote data**. It fits the XML/XSLT stack naturally.
- **Flip to Denmark first if:** (a) the Folketinget terms permit re-publishing the documents *and* a legitimate way to fetch the PDFs exists (agreement, or a browser-class fetch the terms allow); and (b) you can review Danish legal text, or accept machine translation for QA.
- Cheap way to keep Denmark open: the data model and importer are country-neutral (§3). A Danish adapter needs ODA for the process skeleton + votes and Retsinformation XML for laws.

---

## 2. The gap (checked)

| Area | Belgium | Denmark | General ("git for law") |
|---|---|---|---|
| Votes by member | Covered: Partijgedrag (active, Dec 2026), mijnkamer.be, Kamerlens; legislature 56 (2024-) mostly | Covered by several small hobby repos (0–46 stars) | Mature (GovTrack, OEIL) |
| Search across debates and dossiers | Kamerlens (live, 4 languages) | Official ft.dk | Mature |
| **Version history of one bill with text diffs between versions** | **None found** | **None found** | Only The Law Factory (France, stale since 2020) is close |
| **Amendments as proposals against a base text, with author, target, outcome (adopted / rejected / withdrawn)** | **None found** | **None found** | Not solved outside US/EU data feeds |
| Link bill → published law → consolidated text | Not built (the pieces exist on Justel and the Chamber page) | Not built (retsinformation XML exists; no join to the bill) | Consolidated law is crowded: legislation.gov.uk, Indigo, Archeo Lex (stale), Tricoteuses |
| Bilingual aligned bill texts | None found | n/a | n/a |
| Django + XML/XSLT + PostgreSQL + HTMX implementation | none | none | Indigo (Django, but GPLv3, Vue front end, Akoma Ntoso) is the nearest reference |

**Reading of the gap.** The white space is real in both countries and general: *the bill-stage view (before enactment) joining text versions, tabled amendments, their authors and outcome, and the final law.* Crowded and not worth competing with: vote trackers, search, consolidated law. A search by agents is incomplete (English/GitHub-biased); "none found" is not "none exists", and Belgian sites in Dutch/French were checked only through the project pages above. Official Folketinget's own site could not be opened (403), so what it already shows for a Danish bill is unknown.

Architecture references to copy: legislation.gov.uk (work / expression structure with dates), Indigo (Akoma Ntoso in Django), Regards Citoyens' Law Factory (bill-stage diff). Standards for the data model: Akoma Ntoso (OASIS LegalDocML), ELI, FRBR — as a later export, not the first schema.

---

## 3. Architecture (revised 2026-12-24 after an independent review)

One Django project on PostgreSQL. Pages are rendered on the server; HTMX swaps fragments (comparison panel, evidence); one small React component is an optional enhancement of the comparison panel and the page works without it.

- **Apps.** `sources` (manifests, fetching, snapshots, dossier page), `legislation` (document text, amendments, project XML, comparison), `proceedings` (sittings, roll calls, decisions, members), `reader` (pages, API), `crosscheck` (since work item 29: each extraction step done again by independent program methods, and the stored comparison of their answers), plus Django admin as the editor's review desk under `/review/`.
- **Evidence first.** Every stored fact points to an immutable snapshot of the exact bytes (raw digest, content digest, URL, who obtained it and when). Parser versions are recorded per import run.
- **Never infer.** Listed author ≠ support ≠ vote ≠ influence; proposal ≠ adoption ≠ publication. Links between records that the sources do not state in a machine-readable way (which roll call decided which amendment) are made by an editor in the manifest, shown as such, and backed by a quoted passage.
- **Fail loudly.** Layout drift, a truncated page, totals that do not add up, a name that matches two members → the import stops or a review item is opened; nothing is guessed.
- **Source kinds plug in.** `sources.importer.register(kind, handler)`; each handler parses without the database and writes inside one transaction per case.
- **Bulk reading is the exception to three rules above.** Dossiers read in bulk have no editor. Their pages and texts are stored one page or one document per transaction; a text stored by the bulk text step records its extractor version on the text and no import run; and no review items are opened for them (what cannot be opened is listed on the document's page). The versions of their text are found by software from the marks the Chamber prints, stored with that origin and shown with a warning that no editor checked them; a missing mark means no version. A case file written later for such a dossier takes it over. The scheduled refresh (work item 22) opens review items for these dossiers all the same, of kinds that start with `refresh-`: they report a step of the run that failed (a page the parser refuses, a request that failed, a text that could not be read), not a reading an editor must make, and the refresh closes them itself when the step succeeds. They are listed on the review desk only: the public data of a dossier and a release leave them out, and they do not block a release.
- **Jurisdiction boundary.** Everything Belgian (hosts, page and report parsers, labels) sits in parser modules; core models carry `jurisdiction` and `chamber`. Denmark would be a second set of parsers.

Deliberate deviations from `Who-Wrote-the-Law.md` (that file is the original design and is now historical where it differs): manifest in TOML (standard library) instead of YAML; `pdfplumber` (MIT licence) instead of PyMuPDF (AGPL, which would oblige this project to publish under AGPL); since work item 29 the second reading of a PDF uses `pypdfium2` (its package states "BSD-3-Clause, Apache-2.0, dependency licenses"; it wraps PDFium, which is not a copyleft licence either), chosen over PyMuPDF for the same reason and over `pdfminer.six`, which is the engine under `pdfplumber` and so would be no second reader; four apps instead of five; React is optional rather than required; SQLite only for local test runs. Tests live under `tests/`.

---

## 4. Work items (each = one OpenSpec change = one commit on `main`)

Order revised after the review: the first item is hardened before anything is built on it, votes come after amendments (a vote must be linked to something), and the former "compare and permalinks" item is split.

| # | OpenSpec change | Outcome you can see | Est. hours (one developer) | State |
|---|---|---|---:|---|
| 1 | `add-evidence-foundation` | Import a Chamber dossier page into immutable snapshots; `check_case`; overview page | 9–13 | Done |
| 2 | `harden-evidence-foundation` | Review fixes: truncated pages refused, nothing printed dropped, content digest, strict manifest, public-mode security, container smoke test in CI | 6–8 | Done |
| 3 | `add-document-text` | PDF snapshots; per-page text in language columns; quotable anchors | 8–12 | Done |
| 4 | `add-amendments-and-review` | Each amendment as its own record (number, sponsor as printed, target, text, justification, withdrawn marker); review items for the editor | 10–14 | Done |
| 5 | `add-plenary-votes` | Roll calls with every member's ballot, totals cross-checked between the two places the report prints them; decisions linked to amendments by the editor with the quoted passage | 12–16 | Done |
| 6 | `add-xml-reader` | Project XML per document, schema-checked, rendered by XSLT; "same text as document 001" resolved | 10–14 | Done |
| 7 | `add-compare` | Word-level comparison of two text stages with insertions and deletions marked accessibly | 10–14 | Done |
| 8 | `add-releases-and-api` | Numbered releases with permanent links; read-only JSON | 6–9 | Done |
| 9 | `add-timeline-and-case-b` | One timeline per dossier from all sources; second dossier 55K3469 through the same pipeline | 8–12 | Done |
| 10 | `add-compare-island` | Optional React enhancement of the comparison panel; deployment notes | 6–10 | Done |
| 11 | `add-change-inspector` | Select a change in the comparison: wording before and after, where printed, amendment proposing it, plenary decisions, the paragraph in every version | 4–6 | Done |
| 12 | `add-corrections-and-reports` | Public corrections log; "report an error" form on every page; retention job (idea taken from taiwanmemo-kit, no code copied) | 4–6 | Done |
| 13 | `add-timeline-lanes` | Timeline as a table with a column per place of the procedure | 2–3 | Done |
| 14 | `add-legislature-import` | Read the dossier page of every number of a legislature at the site's pace; filtered, paged start page | 4–6 | Done |
| 15 | `add-member-pages` | List of members and a page per member from the printed author lines; links from bills and from search | 3–5 | Done |
| 16 | `add-bulk-document-text` | Text of the main document and of each adopted text for dossiers read in bulk (`import_texts`); first 50 dossiers read | 4–6 | Done |
| 17 | `add-detected-versions` | Versions of the text found by software in the stored texts of bulk dossiers, marked as not checked; comparison for them (`find_versions`) | 4–6 | Done; finder hardened on the whole legislature in `harden-detected-versions` |

Sum for the Belgian pilot (items 1–10): 85–122 hours. Dates: no cut date is planned.

**Rule used for every item:** OpenSpec propose → apply → verify (`openspec validate`, tests, check against the saved official pages) → archive → commit. The owner approved building all items without a review stop between them (2026-12-24); the code is published at github.com/yuna-yang/ParliamentGit.

---

## 5. What was verified, and what was not

See `README.md` ("Verified") for the current list; it is updated with every work item.

**Verified where:** on the authoring machine, tests run on SQLite in memory and the second case was fetched live through the project's own fetcher. The checks on GitHub (first passed 2026-12-24) run the migrations and tests on PostgreSQL, including the trigger that protects snapshots, and build and start the container stack. Not yet tried anywhere: an import inside the containers and the public profile with TLS. Saved official pages and PDFs are read from `var/inbox/`.
**Out of scope so far:** French page labels, the Senate site (it blocks scripts), scanned PDFs. **Out of scope for good:** other countries (Denmark was considered and dropped).

---

## 7. Next scope (decided by the owner on 25 December 2026)

**The site is about documents.** A member appears only where a document names them: as a signatory of a bill or an amendment, or as a ballot in a vote on a text. There are no member scores, rankings, cohesion figures, co-signature tables or lists of written questions per member.

**No other level of government.** The Senate, the regional and community parliaments, local councils and the European Parliament are not planned. The Flemish Parliament has a usable official interface (`https://ws.vlpar.be/e/opendata`, checked by a research agent on 2026-12-25) and would be the first candidate if this rule is ever lifted.

**Sources stay stored, not fetched when a reader opens a page.** The Chamber offers no interface for bill texts, amendment sheets or plenary reports (PDF and HTML only); reading a PDF into comparable text is too slow for a page request; the site fetches one page per 5 seconds; search and the overview need every text at once; and the stored snapshot is the proof of what the source said on a date. `var/` with the database was 1.3 GB on 2026-12-25.

**Correction to section 1.1 and section 6:** `https://data.dekamer.be/` is no longer only the 2016 concept page. On 2026-12-25 `https://data.dekamer.be/opda/v3/api-docs` and `https://data.dekamer.be/opda/actr/6383` answered with JSON (members, bodies, written questions). Every answer carries the Chamber's own notice that the data are test data and not necessarily complete or up to date, so it can support a lookup but not be the only source of a published fact. It still has no bill, amendment or vote records.

### 7.1 Work items, in order

Sizes are small / medium / large for one developer; no hours were estimated. One pull request per item; the owner reviews and merges each before the next starts.

| # | Work item | Outcome you can see | Size | Depends on | State |
|---|---|---|---|---|---|
| 18 | Fix the status field | 208 of 1,961 dossiers held a date where the status should be (counted in the local database on 2026-12-25): their pages print no status and print the submission date without a label. The parser no longer takes a date for a status; `reparse_pages` read the stored pages again without a request and corrected the 208 (no status, submission date filled). After review: that date is shown and exported as printed without a label, and rows without a label elsewhere on the page are kept | small | none | Done |
| 19 | Change overview | Per dossier: paragraphs unchanged, reworded, added, removed between the introduced and the adopted text; one page for the legislature with where bills stop, by government bill and member bill. Coverage is stated first. About 30 comparisons are read by hand before any total is published. Built: `/overview/56/`, the block on each dossier, `build_change_summary`, `coverage`, `sample_comparisons`; the reading by a person is still open (checklist drawn, 8 spot-checked by software reading, see README). After review: the counts are in the working-copy JSON and in no release; a dossier in which a version runs on into an annex is not counted and is named with the reason. Counted again on 2026-12-25 with the merged finder (`stagefinder-0.2`), which ends a version at the annex headings it knows: 350 comparisons, none held back | small | 18 | Done (merged, pull request #12) |
| 19b | Comparison: line ends | A word broken at the end of a printed line and a heading printed inside a stored block no longer count as changes: both are read from the stored line ends, for comparing only, shown as printed, and counted on the page, beside the counts and in the coverage (`diff-0.3`, `summary-0.3`). Legislature 56 counted again on 2026-12-26 on a copy: 103 words set aside in 7 dossiers, 1,323 places divided in 98; unchanged paragraphs 21,330 → 21,888 in Dutch and 21,682 → 22,217 in French. Still shown as changed with the same wording: at least 255 of 13,436 Dutch and 183 of 13,112 French rows (paragraphs stored as one block in one printing and as several in the other). The refresh reads the main document of a pending bill that holds no text. The checklist for the reading by hand was drawn under `diff-0.2`; 5 of its 30 dossiers have other counts now. After review: the outcome no longer depends on which version is named first (both orders aligned, the closer one taken; the 704 stored counts did not change); the cross-check's second count takes the same divided blocks and was run again for the counts (374 agree, 168 within tolerance, 32 disagree of 574; 371, 166 and 37 under `diff-0.2`); main documents that never answer no longer end every later refresh before it looks at new numbers | small | 19 | Done (merged, pull request #18) |
| 20 | Citations and data | Copy-citation on paragraphs, changes and votes; links that restore the compared versions; paged JSON; CSV download | small | none | Done (merged, pull request #11) |
| 21 | Deployment kit (was: first deployment and reader test) | Everything needed to put the site on one small server, built without a server: the stack for a server with TLS from the proxy (`docker-compose.prod.yml`), nightly encrypted backups with a restore drill, a smoke test, `manage.py deploy_check`, the runbook (`docs/DEPLOYMENT.md`, "First deployment on a server") and the page for running the site (`docs/OPERATIONS.md`). **Nothing is deployed: the deployment waits for the owner's choice of hosting** (also open: the domain name, the storage for backups, the check-in monitor, the contact address sent to the Chamber). **The reader test was skipped by the owner's decision.** Run on a laptop without Docker, never on a server; what was and was not run is in README, "Verified" | medium | 19 | Done (merged, pull request #19); deployment waits for the owner |
| 22 | Scheduled refresh | See 7.2 | medium | 21 | Done (merged, pull request #13) |
| 23 | Texts of pending bills, then full-text search | Main document of every dossier read (1,643 dossiers had no stored text on 2026-12-25, while the text step for adopted dossiers was still running); search over the stored text in Dutch, French and German with passage results; topic pages from the descriptors the Chamber prints (present on 746 of 1,961 dossiers, 38%, on 2026-12-25). Built: `import_texts --scope main` (bills first, announced, bounded; tried on 15 documents, the full run of about 1,540 requests and three hours is the operator's), `/search/` with passages, filters and a statement of what is searched (a full-text index per paragraph on PostgreSQL, filled by `build_search_index`; a simple labelled search on SQLite), `/topics/` and a page per main descriptor as printed (738 of 1,963 stored dossiers print one). Not built: a JSON form of the search; search without accents. After review: a very common word that the PostgreSQL index does not hold is said on the page or refused, never dropped silently; at most ten titles come before the paragraphs; a filter on type or status no longer takes the search off the index; the announcement of the text step counts an answer that was not a PDF as a request | medium | 22 | Done (merged, pull request #14) |
| 24 | Amendment sheets for every dossier | Each amendment as printed (number, signatories as printed, target, wording, justification), shown under the paragraph it matches. A 20-sheet trial and its refusal rate come first | large | 23 | Done (merged, pull request #16) |
| 25 | Votes for the whole legislature | Every named vote with each ballot, tied to the passage of the report. The reader built on two reports of legislature 55 fails on the first report of legislature 56 tried, so it is extended first | medium | 22 | Done (merged, pull request #20) |
| 26 | Person lookup | One person behind each printed name, from the Chamber's data service and the member keys of the dossier pages, matched by name and never by number alone. Built: `read_register` (18 requests to data.dekamer.be for legislature 56; the service calls its data test data), `match_names` (a match only when exactly one person of the roster fits; a minister is never joined to a member), the cross-check `sheet-signatories`, links on the amendments and vote pages, lists of signatures and ballots on the member page, the rates on the members page, key and outcome per name in the amendments and ballots files and JSON, `roster.csv`, `register_lines.csv`. Legislature 56 on the local copy on 2026-12-26: 14,302 of 14,461 signature lines (98.9%) matched, 0 ambiguous; 46,043 ballots of the 15 trial sittings all matched (measured apart); signatories of 706 of 804 sheets agree with the dossier page, 13 disagree, 85 not compared. Not built: the group on the date of a signature or vote (the register's lines are shown with their dates instead); an editor's confirmation of a match | medium | 24 or 25 | Done (merged, pull request #21) |
| 27 | Follow a dossier | Atom feeds of the changes the refresh records (new dossier, document listed, status, date, calendar line, text stored, version found): the whole site with a filter by kind, one dossier, one topic. No e-mail, no accounts, no feed per member. Votes are not in the feeds: the refresh does not read them (item 25). Built: `/changes/feed/`, `/d/<code>/feed/`, `/topics/<descriptor>/feed/`, the newest 100 entries each, "not modified" answers for a reader that asks again, addresses from the new setting `SITE_URL`, "Follow" links on the pages. Also in this item: the licence of the site's own compilation is CC BY 4.0 (`LICENSE-DATA.md`) | small | 22 | Done (merged, pull request #15) |
| 28 | Why it changed | Passage of the committee report and its printed vote line for each changed article, then the opinion of the Council of State. About 30 reports are labelled by hand before anything is shown. Built: beside a reworded or removed paragraph a collapsed line “Printed under this article number: the commentary (document 001, p. 14) · the committee report (document 002, p. 11)”, each passage with its page of the official PDF; a Discussion page per dossier with every passage by article and what was not read; `read_discussion` (the printed parts of the main document from its headings, `sections-0.2`; passages at the article headings, `passages-0.1`) and `import_reports` (committee reports of compared dossiers, `reports-0.2`, vote sentences kept as printed); a passage is tied to an article by the printed heading alone and shown only through the numbering of the version it speaks of, under an article of the version's own (a heading quoted from another act opens none); the opinion of the Council of State, in the numbers of the preliminary draft, and a report whose text is not established are listed and shown beside no change; the parts are cross-checked against the PDF bookmarks (`document-parts`: 207 of 226 agree); CSV, JSON, coverage, search label. Tried on 20 reports (17 with a discussion of the articles read, 3 that print no article heading); after review on 2026-12-26 7,037 of 10,496 Dutch reworded or removed paragraphs had a passage beside them (from the commentary or one of the 20 reports). **Nothing of it is shown until `DISCUSSION_SHOWN=1` (off by default), which waits for the reading by hand of about 30 reports. Not done: that reading, and the full fetch of the 481 remaining reports (about 91 minutes)** | large | 24 | Done (merged, pull request #22); shown only after the hand reading of about 30 reports |
| 29 | Cross-check of the extraction | Every extraction step (where a version starts and ends, the text read from the PDF, number and date of a document, counts of changed paragraphs, amendments on a sheet) answered again by one to three independent program methods; the answers stored side by side, agreement shown as "N program methods agree" and never as verified, disagreements listed for the owner at `/checks/<legislature>/`. A bookmark of the PDF gives pages and is never counted among the methods that give the same paragraphs; a last paragraph that differs at all is a disagreement (the tolerance of 6 blocks is for the first paragraph only). The rules a dossier page must satisfy have one source and are counted apart, as "no rule is broken" or "a rule is broken", never as agreement. First ways are not changed: what the second ways reveal in them is recorded with counts as follow-ups | medium | 17, 19, 24 | Done (merged, pull request #17) |
| PREP-0 | Rebuild from the archive only | First fix of the cross-check fix plan (the methods that disagree are fixed at the root and everything is rebuilt offline): `--archive-only` for `import_texts` (both scopes), `import_amendments` and `import_reports`, as `import_votes` has it. No call reaches the fetcher; a document without a PDF in the archive is counted as waiting and left as it is. `import_texts` gets `--dry-run`, and the dry runs count a kept answer that is not a PDF as a request, so their request count is the waiting count of a run with the switch | small | 29 | Built on branch `fix/archive-only-rebuild`; pull request not opened yet |
| PREP-1 | Cross-check: "the sources differ", reasons for "not comparable", one rules file per check | A new verdict "the sources differ" (`conflict`) for rows where the Chamber's own documents print two different values: refused unless both printed values, each with its source, place and two readings, are stored, and shown on `/checks/<legislature>/`, the view of one dossier and the sitting page. Every row not comparable names a fixed reason class, and `cross_check` prints the rows of each. Each check's rules are in a file of their own (`crosscheck/rules/`) with a rules version in its digest. No verdict changed: on a copy of the local database all 14,131 rows were computed again with the same verdicts (README, "Verified") | small | 29 | Done (pull request) |
| VOT-1 | Cross-check of votes: the check's own reading | The second reading of the votes (`vote-count-0.2`) knows a marker or a heading of the annex by its words, compared without spaces, accents or capitals, in either order, with any dash and a status such as "annulled", and imports no pattern, label or helper from the vote reader (a test fails otherwise). It counts every marker, those that carry an earlier result over, and the signs of a vote with no number; the check of the vote numbers compares each vote's markers, line in the annex and form, and the series 1 to n (a vote printed as annulled, in the annex or by a sentence of the body, is no gap; the series is checked up to 1,000 and a higher number is named on its own). On a copy of the local database the sittings whose vote numbers disagree rose from 7 to 12, as the fix plan expects; vote-totals unchanged (README, "Verified") | small | PREP-1 | Built on branch `fix/vote-counter-independent`; pull request not opened yet |

Examined and not planned: export in Akoma Ntoso or Popolo (no reader asked for it); joining written questions to bills by a shared subject term (it would attach unrelated questions); showing the lobby register or mandate declarations beside a member (fairness); automatic flags that the Dutch and French versions differ (most would be extraction errors).

### 7.2 Scheduled refresh (item 22)

Today every import is started by hand and a stored dossier page is not fetched again. A site that follows a running legislature needs a repeated extract, transform and load step:

1. **Find what may have changed.** New dossier numbers above the highest one stored; dossiers whose status is not final; plenary sittings held since the last run.
2. **Fetch at the site's pace** through the existing fetcher (allowlisted hosts, one request per 5 seconds). A page whose content digest equals the stored one adds no snapshot.
3. **Parse and load** with the existing commands (`import_legislature`, `import_texts`, `find_versions`, later the amendment and vote steps), each resumable, one dossier or document per transaction.
4. **Record what changed** in one table (new document, new stage, new version, new vote). The feeds of item 27 and a "changed since the last run" page read from it.
5. **Fail loudly.** A run that stops, a layout that no longer parses or a count that does not add up is logged and reported to the owner; the previous data stay in place.

Run by a timer on the host that starts a one-shot container, once a night. No queue, broker or workflow server: the volume is a few hundred requests a night.

Built by item 22 (2026-12-25, `manage.py refresh`, described in `docs/DEPLOYMENT.md` under "Nightly refresh"): steps 1 to 5 for dossier pages and for the texts of the main document and the adopted texts. Three points differ from the list above. Plenary sittings held since the last run are not looked for: the vote reader fails on the reports of legislature 56 and is item 25. Numbers that are not stored are also asked for when they lie just below the highest stored one (5 such numbers on 2026-12-25), because a number can be given before its page is online. A change that fits none of the listed kinds (a title, a removed document, a corrected date) is recorded as "other change on the dossier page" instead of being left out. Open dossiers are asked for in the order of the last time they were asked for, whether that request gave a page that was compared or failed, so that pages that fail every night cannot hold up the others (review of 2026-12-25). Which statuses are final is written in the specification `openspec/specs/scheduled-refresh/`. The timer files are in `docs/deploy/` and have not been run: there is no server yet.

### 7.3 Operating decisions (made on 2026-12-25 by the assistant at the owner's request; each can be overruled)

| Question | Decision | Why |
|---|---|---|
| Where it runs | One small virtual server in the European Union running the existing compose stack (web, PostgreSQL, Caddy for TLS). No managed database, no cluster. The provider is chosen at item 21; nothing in the stack depends on it | The load is one read-only site and a few hundred fetches a night; one machine is the least to maintain, and the data stay under EU law |
| Who starts the nightly run | A systemd timer on that server starts the one-shot `import` container. Not GitHub Actions: it would need the production database password outside the server | Keeps secrets on one machine |
| How a failure reaches the owner | Two signals. (1) The run reports start, success or failure to a check-in monitor that sends an e-mail when a run fails **or does not report at all**. (2) Each run writes one row (start, end, counts, error) shown on the review desk | A job that silently stops running is the common failure, and only a missed check-in catches it |
| Layout drift | A page that no longer parses stops that step, keeps the saved copy and opens a review item; the other steps continue | Existing "fail loudly" rule; one broken source must not block the rest |
| Old snapshots | Kept for good, every one. A changed page adds a snapshot; none is replaced or deleted | The snapshot is the proof of what the source said on a date; the whole archive was 1.3 GB |
| Backups | Nightly database dump and a copy of the snapshot files to storage outside the server, encrypted; 30 daily and 12 monthly copies kept; a restore is tried once before the site is announced and then twice a year | A backup that was never restored is not known to work |
| Counts in `README.md` | "Verified" stays a dated log and is not rewritten. Current counts come from the database: a coverage block on the overview of item 19 and a `coverage` command printing the same figures | Hand-kept totals were already behind three times in one day |
| Readers' data | No accounts, no e-mail addresses, no tracking cookies; server logs kept 14 days | Nothing to protect is the cheapest protection |

## 6. Source index (for the claims above)

Belgium: dekamer.be robots.txt (Crawl-delay 5) · `https://www.dekamer.be/flwb/html/55/N/55K3719.html` · `https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf` · plenary reports `https://www.dekamer.be/doc/PCRI/html/55/ip300x.html` · `https://data.dekamer.be/` (2016 concept page) · Justel via ELI `…/eli/wet/2016/04/22/2016003166/justel` · projects: kamerlens.be, partijgedrag.be, mijnkamer.be, Parliament-in-Data scraper (stale 2023).
Denmark: `https://oda.ft.dk/api/` (OData v3) · `https://www.retsinformation.dk/eli/lta/2025/1764/xml` (LexDania 2.1) · `https://api.retsinformation.dk/` · projects: lkarlslund/lovkilde, bgarcevic/danish-democracy-data.
General: legislation.gov.uk developer URIs · github.com/laws-africa/indigo · github.com/regardscitoyens/the-law-factory (stale 2020) · OASIS Akoma Ntoso 1.0.
