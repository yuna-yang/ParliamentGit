## Why

The site shows every name as a document prints it: "Cor Van Tester (Groep A)" under an amendment, "Van Tester" in its heading, "Van Tester Cor" under a vote. A reader cannot follow one member across these prints, and a member's page lists only the documents whose dossier page carries the member's key. Work item 26 of the development plan asks for a lookup, "one person behind each printed name", and the owner's scope decision of 25 December 2026 forbids anything more: no scores, rankings, attendance or loyalty figures, no profiles, no party aggregates. The Chamber's data service (data.dekamer.be) now answers with the seats and political groups of a legislature, and says of all its data that they are test data.

## What Changes

- New app `people`. `manage.py read_register <legislature>` asks the data service, through the bounded fetcher and the host allowlist, for the list of political groups, the list of plenary bodies and each body (18 requests for legislature 56), stores every answer as a snapshot and keeps its dated lines (seat or group, label as printed, begin, end, status, function). Only names, numbers, dates and labels are read; birth dates, addresses, e-mail, photographs, form of address and language group are never read or stored.
- `manage.py match_names <legislature>` makes the roster of the legislature (the persons of the register's plenary assembly and the member keys of the stored author lines, one person when exactly one name on each side is equal, never joined by number) and joins every printed name of the legislature to a person of it: the signature lines under the stored amendments, the names in their headings, and the names under the stored plenary votes. Only typography is set aside (case, accents, spacing, hyphens, order of names, a printed initial); a match needs exactly one person who fits. Several fits stay "ambiguous" with the candidates; a name printed with a title of the government is "government" and never joined to a member; text that is not a name is "not-a-name"; nobody is "none", with the persons that come near. Every outcome is stored per printed text with the reason, the method version and the origin "matched by software, not checked by an editor".
- Cross-check: a new check `sheet-signatories` in `cross_check`: the persons the signature lines of a sheet are joined to against the authors the dossier page lists for that sheet (by member key; by the same rules only for a line without a key). Shown as "program methods agree", never as verified.
- Pages: the amendments page links a matched signature or heading name to the person's page and gives the reason for every other; the member page lists the amendments signed and the ballots as read by software, says how complete that reading is, gives each party text with the dossier page and the day it was printed, and the register's lines with its notice that its data are test data; a person only the register lists gets a page under `actr_<number>`; the pages of a sitting and of a dossier's votes link a matched name under a vote; the members page publishes how many printed names were matched, per place and outcome.
- Data: the amendments file gains a person key, an outcome and a reason per signature line beside `signed_printed`; the ballots file a person key, an outcome and a reason per name; two new files give the roster (`roster.csv`) and the register's lines (`register_lines.csv`); the JSON lists of amendments and of ballots give the outcome of each printed name.

Not in this change: the political group on the day of a signature or vote (`groups_on` exists and is tested; no page uses it); a review desk for editors to confirm or correct a match; rosters of other legislatures than those read; reading the register again (the 18 answers of 26 December 2026 are stored); a release carrying the matches (they are remade at every run).

## Capabilities

### New Capabilities

- `person-lookup`: the register, the roster, the rules of matching, what is stored per printed name, the commands, and what is never stored about a person.

### Modified Capabilities

- `amendments`: a name on a sheet read by software may be joined to a person, never to a listed author or a group.
- `bulk-votes`: a name under a vote may be joined to a person, never to a group.
- `member-pages`: lists of signatures and ballots, the register's lines, party texts with where and when, pages for persons only the register lists.
- `extraction-cross-check`: the check of who put a sheet forward.
- `data-downloads`: name outcomes in the amendments and ballots files; the roster and register files.
- `releases-api`: name outcomes in the lists of amendments and ballots.

## Impact

- Code: `people/` (new app: models, migration 0001, `names.py`, `register.py`, `roster.py`, two commands); `sources/fetch.py` and `parliamentgit/settings.py` (data.dekamer.be on the allowlist, paced with the Chamber's site); `crosscheck/signatories.py` (new), `crosscheck/runner.py`, `crosscheck/about.py`, `crosscheck/models.py` with migration 0003, `reader/checks.py`; `reader/members.py`, `reader/views.py`, `reader/sittings.py`, five templates; `releases/datasets.py`, `releases/lists.py`.
- Data: five new tables; no fetched data is changed, no table of the amendments or votes gains a column.
