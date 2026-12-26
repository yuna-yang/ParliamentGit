## Why

The comparison shows *what* changed between the text as introduced and the adopted text. The Chamber's own documents print, article by article, what was said about each article: the commentary on the articles in the explanatory memorandum and the opinion of the Council of State (both already in the stored text of document 001, outside the region of the bill), and the committee reports (VERSLAG / RAPPORT), of which almost none were stored. A reader who sees that article 5 changed cannot see, beside it, what these documents print under "Art. 5" without opening three PDFs and finding the page.

The trap is the numbering. The commentary speaks of the articles of its own bill; the Council of State gives its opinion on the preliminary draft, whose articles can be numbered otherwise; a report of the second reading speaks of the articles adopted at first reading. A passage tied to the wrong number would put the remarks on one article beside another.

## What Changes

- New pure reader `legislation/sections.py` (`sections-0.2`): marks the printed parts of a main document (memorandum, commentary on the articles, preliminary draft, impact analysis, opinion of the Council of State, the bill, coordination tables, annexes) from the headings printed in Dutch and French, after the first page. Article headings printed in the general part of a memorandum with no commentary heading above them are counted and noted as not read.
- New pure reader `legislation/passages.py` (`passages-0.1`): article headings ("Art. 5", "Artikelen 5 tot 9", "Article 5", "Art. 5 à 9", "Art. 4/1 (nieuw)", "Enig artikel") on a line of their own, the passage under each to the line before the next heading of its language, and the article a paragraph of a version stands under.
- New pure reader `legislation/reports.py` (`reports-0.1`): the reading a report names on its first page, its parts under Roman numerals, the passages of its article-by-article discussion and its votes part, and the sentences that print a vote of the committee, kept as printed. The discussion ends at the rapporteur's signature or an annex or a note of the legal service.
- `legislation/discussion.py`: stores the readings with origin "software" (`DiscussionReading`, `DocumentSection`, `Passage`, `VoteSentence`) and decides whose article numbers each part follows (`numbering`, `basis_document`, `basis_note`). Only a part with a basis document is shown beside a change; every other passage is listed and counted.
- New command `import_reports <legislature>` (`legislation/bulkreports.py`), modelled on `import_amendments`: the committee reports of the dossiers that have a comparison, through the bounded fetcher, archive first, one document per transaction, resumable, `--dry-run`, `--limit`, `--from`, `--to`, stop rules, a JSONL log, an error exit when a file was not obtained or read or a discussion could not be read; dossiers with a case file are untouched.
- New command `read_discussion <legislature>`: reads every stored main document and report not read by the running readers (no request) and stores, per compared dossier and language, how many reworded or removed paragraphs have a passage beside them (`DiscussedCount`).
- Pages: under a reworded or removed paragraph of the comparison a collapsed line "Printed under this article number: the commentary (document 001, p. 14) · the Council of State (numbers of the preliminary draft) (document 001, p. 78) · the committee report (document 002, p. 11)", each passage with its page of the official PDF; the change inspector shows the start of each passage; a Discussion page per dossier (`/d/<code>/discussion/`) with every passage by article, the vote sentences, whose numbering each part follows, and what was not read; a page per passage. No text says that a passage is the reason for a change.
- Coverage figures on the overview and in `coverage`; search results from a report labelled "committee report"; `/downloads/passages.csv`, `/downloads/committee_votes.csv` and two paged JSON lists; `docs/API.md`; the runbook; `deploy_check` names the step as one it does not look at.
- Cross-check `document-parts`: the parts found from the headings against the bookmarks the typesetting leaves in the PDF (AVP, RVS, PRJ).

Not in this change: the full fetch of the 483 reports not stored (about 91 minutes, run by the owner after merge); the reading by hand of about 30 reports that the plan asks for before anything is shown (the pages carry the software warning; whether they are shown before that reading is the owner's choice); article headings in a memorandum without a commentary heading (counted, not read); the general discussion and hearings of a report; opinions of the Council of State published as a document of their own; votes by name in committee; any link from a vote sentence to an amendment or a result.

## Capabilities

### New Capabilities

- `article-discussion`: the three readers, whose numbering a part follows, the two commands, the Discussion and passage pages, and what is stored as not read.

### Modified Capabilities

- `text-compare`: a changed paragraph names what is printed under its article number.
- `change-detail`: the inspector shows those passages.
- `text-search`: committee reports are counted and labelled.
- `data-downloads`: two files.
- `releases-api`: two paged lists.
- `extraction-cross-check`: the check `document-parts`.
- `change-overview`: coverage counts the discussion.
- `deployment-kit`: the readiness command names the step.

## Impact

`legislation/` (models, migration 0010, five modules, a command), `reader/` (a module, a command, two templates, the comparison and inspector templates, search, coverage, `deploy_check`), `releases/` (lists, datasets), `crosscheck/` (parts, runner, about, migration 0003), tests, `README.md`, `docs/API.md`, `docs/DEPLOYMENT.md`, row 28 of the plan. No new dependency.
