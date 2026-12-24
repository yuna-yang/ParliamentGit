# Parliament Git — development plan

Draft 1 · 24 December 2026 · replaces nothing: the product design stays in `Who-Wrote-the-Law.md` (Belgium, two cases, reader experience, data model). This plan answers three questions that document left open: **which country, what is the real gap, and in what order to build**.

Evidence labels: **probed** = fetched live on 2026-12-24 and re-checked by a second agent; **documented** = read in official documentation; **second-hand** = search snippet or a summary, not opened. 

---

## 1. Decision: build on Belgium first, keep the core country-neutral, add Denmark second

**Recommendation: Belgium (federal Chamber) as the first jurisdiction. Denmark becomes a second adapter once its two open questions (licence, PDF access) are answered.**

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

## 3. Architecture

One Django project, PostgreSQL, server-rendered pages first, HTMX for search/filters/evidence drawer, one React component for the comparison panel (as in `Who-Wrote-the-Law.md` §04). New in this plan:

- **Jurisdiction adapter boundary.** Everything country-specific (host allowlist, fiche/page parsers, vote parsers, label maps, legal-text source) lives in one adapter module per jurisdiction. Core models carry `jurisdiction` and `chamber`. Belgium is adapter #1 (`sources/fiche.py` today); Denmark would be #2.
- **Evidence first.** Every stored fact points to an immutable source snapshot (digest, URL, parser version). The first work item builds exactly this and nothing more.
- **Never infer.** Listed author ≠ support ≠ vote ≠ influence; proposal ≠ adoption ≠ publication. The reader page already enforces this wording and the OpenSpec specs make it a requirement.
- **Fail loudly.** Layout drift, bad dates, another dossier's PDF link → parse error naming the problem; snapshot kept; no half-written rows.

Stack fit: Python/Django/PostgreSQL/Docker/HTML-CSS are in use now. XML + XSLT arrive with work item 2 (project XML, lxml XSLT 1.0). HTMX and React arrive with items 5–6. Deviations from the earlier spec, all deliberate: manifest in TOML (stdlib, no dependency) instead of YAML; tests under `tests/` at the repository root; SQLite is allowed *only* for local test runs and requires an explicit setting.

---

## 4. Work items (each = one OpenSpec change = one pull request, reviewed before the next)

| # | OpenSpec change | Outcome you can see | Est. hours | State |
|---|---|---|---:|---|
| 1 | `add-evidence-foundation` | Import a Chamber dossier page into immutable snapshots and records; `check_case` verifies expectations; overview page `/d/55K3719/`; CI and container definitions | 9–13 | **Built, awaiting your review** (48 tests pass) |
| 2 | `add-plenary-votes` | Parse plenary roll calls (votes 071 and 072 of case A); sponsor of amendment 2 shown voting *no* then *abstaining*; withdrawal ≠ rejection; totals checked (0+99+27=126; 70+23+29=122) | 10–14 | Proposed (planning only) |
| 3 | `add-pdf-text-and-xml` | Extract bill/amendment PDF text to project XML, bilingual columns, resolve "same text as /001" references; XSLT reader with stable paragraph IDs. **Starts with a measured spike on PDF extraction quality (not tested for either country yet).** | 13–18 | Not started |
| 4 | `add-amendment-targets` | Link each amendment to the bill article it targets; adopted / rejected / withdrawn status | 8–12 | Not started |
| 5 | `add-compare-and-permalinks` | Diff engine, releases, permalinks, HTMX evidence drawer, React compare panel, accessibility pass | 12–18 | Not started |
| 6 | `add-case-b-committee-insertion` | Third use of the pipeline: 55K3469 (committee insertion, published law via Justel) — tests reuse on a new dossier | 9–14 | Not started |
| 7 | `add-denmark-adapter` | Only after the Folketinget terms are read and PDF access is settled | 15–25 | Gated |
| 8 | `add-release-and-deploy` | Usability test with 3 people, backup/restore test, deployment | 8–12 | Not started |



**Rule used for every item:** OpenSpec propose → apply → verify (`openspec validate`, tests, real-data check) → one reviewable diff → you review → merge on your word → next item. Item 1 is done up to the review step. The folder is not yet a git repository, so the "diff" is the working tree; the decision file asks how you want version control started.

---

## 5. What was verified, and what was not

Verified (item 1, run on this machine): 48 automated tests pass (parser, manifest, bounded fetcher against a local server, import idempotence, immutability, failure paths, reader page, escaping); the real 55K3719 dossier page (saved copy from 2026-12-24) imports into 5 Chamber documents + 1 Senate transmission, `check_case` passes (document types, amendment 004 authors Van Quickenborne and Loones, law date 2024-05-15, Gazette no. 110), and re-import creates no duplicate snapshot or rows; `openspec validate` passes; the page renders and an unknown dossier gives a plain 404.

**Not verified:**
- Docker image and compose were not built or run (Docker is not installed here); CI file parses but has not run. PostgreSQL was not run locally (tests use SQLite); the same models and migrations are meant to run on PostgreSQL in CI.
- Live fetching of a Chamber page through the project's own fetcher was not run (only the saved page and a local test server); the 5-second spacing and host allowlist are unit-tested.
- PDF text extraction quality, bilingual column layout and scanned amendments: untested.
- Senate site (blocks scripts), French-language dossier labels, procedure/calendar sections: not parsed yet.
- Denmark: licence terms unread; `ft.dk` unopened; amendment adoption outcome per amendment unchecked.
- "No existing project found" is limited by the search tools used.

## 6. Source index (for the claims above)

Belgium: dekamer.be robots.txt (Crawl-delay 5) · `https://www.dekamer.be/flwb/html/55/N/55K3719.html` · `https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf` · plenary reports `https://www.dekamer.be/doc/PCRI/html/55/ip300x.html` · `https://data.dekamer.be/` (2016 concept page) · Justel via ELI `…/eli/wet/2016/04/22/2016003166/justel` · projects: kamerlens.be, partijgedrag.be, mijnkamer.be, Parliament-in-Data scraper (stale 2023).
Denmark: `https://oda.ft.dk/api/` (OData v3) · `https://www.retsinformation.dk/eli/lta/2025/1764/xml` (LexDania 2.1) · `https://api.retsinformation.dk/` · projects: lkarlslund/lovkilde, bgarcevic/danish-democracy-data.
General: legislation.gov.uk developer URIs · github.com/laws-africa/indigo · github.com/regardscitoyens/the-law-factory (stale 2020) · OASIS Akoma Ntoso 1.0.
