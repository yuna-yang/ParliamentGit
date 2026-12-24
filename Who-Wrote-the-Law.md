# Who Wrote the Law?

**Product design and development specification · Draft 0.1 · 24 December 2026**

Belgian federal legislation · English interface · Dutch and French evidence · Solo development

> **Note added 24 December 2026 (after an independent review).** This file is the original product design and stays as written. Where the build differs, `docs/DEVELOPMENT-PLAN.md` section 3–4 is the current statement: the case manifest is TOML, PDF text is read with pdfplumber (PyMuPDF's AGPL licence would bind the whole project), there are four Django apps, the comparison panel works without React, the Official Gazette site is link-only because its robots file forbids automated fetching, and the milestones in §09 are replaced by the work-item table there.

## 01 / Product decision

**Build a reader that lets someone select a passage and reconstruct the decisions behind it.** Start with two Belgian Chamber dossiers. One contains a proposal whose author voted against it. The other shows how three new paragraphs entered a bill in committee. These cases test whether the software can tell the difference between writing a proposal, arguing for it, voting on it and changing the law.

The unit of work is a **documented change to a provision**. The first release covers the parliamentary passage of a bill, with links to publication where available. Later amendments to an already enacted law belong to separate dossiers. Do not present an adoption date as an effective date or describe a historical snapshot as current law.

| Person | Task | Successful result |
|---|---|---|
| Reporter | Check whether a politician supported a provision they proposed | Cite the sponsor list, written rationale and individual ballot separately |
| Policy researcher | Find when an exception entered a bill | Identify the target paragraph, committee meeting, outcome and published wording |
| Reader or student | Understand which competing versions failed | Compare the attempted edit with the adopted text without confusing them |
| Editor | Add another dossier or correct a mistaken link | Review evidence, publish a version and preserve the previous citation without editing code |

**Go/no-go question.** Can a reader answer these questions faster and more accurately than with the official dossier and a PDF search? User demand remains untested. The concrete engineering deliverable is an import, review, comparison and publication workflow that works on a third dossier without a new page template.

### Existing work and the opening

| Reference | What to reuse or learn | Product decision |
|---|---|---|
| [La Fabrique de la Loi](https://medialab.sciencespo.fr/activites/la-fabrique-de-la-loi/) | French legislative evolution, debates and amendment analysis | Use article continuity across stages as the organising principle. Avoid claiming novelty for the visualisation. |
| [SenLex](https://www.senate.be/event/20181113_SenLex/databank_brochure_fr.pdf) | Belgian institutional provisions linked to parliamentary preparation and case law | Link readers to legal context. Focus editorial work on small, verifiable changes and competing proposals. |
| [AmendEU](https://www.amendeu.com/about) | EU amendment authorship and source documents | Keep multi-author attribution. Add explicit withdrawal, ballot and outcome evidence. |
| [Kamerlens](https://kamerlens.be/en) | Search across Belgian parliamentary business | Let people arrive by dossier number or a deep link to one paragraph. Avoid building a general alert service. |

The opportunity is to test **one-click access from wording to the procedural record in both languages**. This review establishes overlap and a plausible use case. It does not establish that the combination is unique or that people will pay for it.

## 02 / Two evidence trails

### Case A · The sponsor who voted no

**55K3719 · Animal welfare in Article 7bis of the Belgian Constitution**

Start at the final text. Show that the Chamber adopted the wording transmitted by the Senate unchanged. Then turn on *Show unsuccessful proposals*. Two attempted insertions appear beneath the same paragraph. Nothing in the final textual comparison alone would reveal this dispute.

| Date | What the interface should show | Evidence |
|---|---|---|
| 24 Nov 2023 | Senate adopts and transmits the proposal. Set this as the baseline for the Chamber, not the beginning of the entire Senate history. | [A1 · dossier](https://www.dekamer.be/flwb/html/55/N/55K3719.html), [A2 · /001 p. 3](https://www.dekamer.be/FLWB/PDF/55/3719/55K3719001.pdf#page=3) |
| 13 Dec 2023 and 20 Mar 2024 | Chamber committee considers the proposal. Committee approval on 20 March. Record the report publication on 4 April separately. | [A3 · committee report](https://www.dekamer.be/FLWB/pdf/55/3719/55K3719002.pdf), A1 |
| 25 Apr 2024 | Vincent Van Quickenborne, Open Vld, proposes excluding Constitutional Court review of this paragraph. Sander Loones, N-VA, proposes an express restriction on substantially reducing protection without reasonable justification. | [A4 · /004 pp. 2–4](https://www.dekamer.be/FLWB/PDF/55/3719/55K3719004.pdf#page=2) |
| 2 May 2024 | Withdrawal of No. 1 announced. No vote on it. No. 2 rejected in vote 071 with 0 for, 99 against and 27 abstentions. | [A5 · PLEN 304 §70 and roll call 071](https://www.dekamer.be/doc/PCRI/html/55/ip304x.html) |
| 2 May 2024 | Whole proposal adopted in vote 072 with 70 for, 23 against and 29 abstentions. The final document incorporates /001 p. 3 by reference. | A5 §71 and roll call 072, [A6 · /005 p. 2](https://www.dekamer.be/FLWB/PDF/55/3719/55K3719005.pdf#page=2) |
| 15 and 24 May 2024 | Distinguish the date of the revision from publication in the Belgian Official Gazette. | A1 |

**Why the individual ballot matters.** Loones explains on page 4 of A4 that he sought to clarify legislative intent and would vote against his own proposal. His name appears under *Non / Nee* in 071 and *Abstentions / Onthoudingen* in 072. These are three separate facts. Strike the label “supports” from any interface that derives it from sponsorship.

**A second test of attribution.** Select Katja Gabriëls in A5 §71.03. Her intervention disputes whether the amendments were symmetrical. It occurs in the discussion of the whole proposal after vote 071. Show it as a later comment on the amendments. Never suggest it caused the earlier result. A committee rapporteur is likewise distinct from an amendment sponsor.

**Import trap.** A6 is a pointer to another document. A naïve PDF comparison would interpret the absence of the full text as deletion. Resolve the reference, preserve both documents and show “Same wording, confirmed by /005”. Retain the German column in A2 even if only NL and FR are transcribed.

### Case B · A provision added in committee

**55K3469 · Electronic communications, bill Article 2 → proposed Article 15/1 §5 of the 2005 Act**

This case distinguishes an article of the amending bill from the article of the law being amended. It also tests how to display a successful insertion when the full source chain is incomplete.

| Stage | Verified observation | Source and locator |
|---|---|---|
| Committee, 8 Nov 2023 | The report attributes amendment No. 1 to Barbara Creemers and co-sponsors. It adds three paragraphs concerning a limited prison pilot and reporting obligations. | [B1 · /003 pp. 3–4 and 7](https://www.lachambre.be/FLWB/PDF/55/3469/55K3469003.pdf#page=4), search “Creemers” |
| Decision | The committee unanimously adopted the amendment and then amended Article 2. Record two decisions. The cited passage supplies neither individual ballots nor a numeric tally. | B1, article-by-article vote on Article 2 |
| Plenary, 23 Nov 2023 | The committee text served as the basis for discussion. The whole bill passed 126–0–0. Its title also changed. | [B2 · PLEN 272 §§25 and 40](https://www.dekamer.be/doc/PCRI/pdf/55/ip272.pdf#page=120) |
| Act dated 28 Nov 2023 | Article 2 includes the pilot, evaluation report and reporting criteria. The publication identifies dossier 55K3469. | [B3 · published text reproduced by OpenJustice](https://etaamb.openjustice.be/fr/loi-du-28-novembre-2023_n2023048253.html), [Gazette reference 2023048253](https://www.ejustice.just.fgov.be/cgi/article_body.pl?language=fr&caller=summary&pub_date=23-12-20&numac=2023048253) |

**Evidence boundary.** B1, B2 and the B3 reproduction were inspected. The original amendment sheet /002, the separate committee text /004 and final /005 were not independently retrieved for this draft. The Gazette link is supplied for verification. Show a documented insertion and the corresponding published passage. Keep the co-sponsor list incomplete and the exact pre/post comparison disabled until the underlying snapshots are checked. Do not turn a committee report into a verbatim transcript.

## 03 / Reader experience

The default screen answers “What changed here?” Use a document page with a narrow chronological rail, a wide provision reader and a source drawer. On mobile, put the stage selector above the passage and open evidence below it. A relationship graph is optional. The reading order has to make sense without one.

| Surface | User action | Response and persistent state |
|---|---|---|
| Dossier index | Enter 55K3719 or choose an investigation | Show available languages, date range, stages and missing sources |
| History | Select a meeting, then a later stage | Display two dated snapshots, their chamber and the exact comparison scope |
| Text | Select an insertion, deletion or replacement | Open actor, filing date, meeting, justification, decision and source anchors. Retain the removed text in the earlier version. |
| Alternatives | Enable unsuccessful proposals | Render a separate proposed edit against its named base. Label withdrawn, rejected, pending and unknown distinctly. |
| Debate | Choose a participant | List only documented interventions, including the language, meeting section and whether the link to the provision was explicit or editorial |
| Evidence | Open original or copy citation | Provide dossier, document number, locator, source URL, release ID and stable app URL. Preserve filters on Back. |
| Review desk | Resolve an unmatched proposal | Show source and candidate passage together. Permit accept, correct, defer and explain. Record the editor and timestamp. |

### Three-minute demonstration

1. Open 55K3719. Compare the Senate transmission and Chamber adoption. The text is unchanged.
2. Reveal the two proposed additions. Open No. 2. Follow the signed explanation to the individual ballot. Switch from the amendment to the whole proposal and observe Loones's different vote.
3. Switch to 55K3469. Select bill Article 2. Follow the three added paragraphs to the committee report and the published law. Notice why the 126 votes belong to the bill.
4. Copy a permanent link. Open it in a new tab and confirm that it restores the exact language, comparison, selected proposal and evidence revision.

### Display rules

- Use HTML ins and del with explicit labels and a “changes only” list. Preserve punctuation, negation, dates and qualifiers. Show whitespace normalisation separately.
- Separate a proposal preview from the adopted timeline. Never construct an authoritative text by applying all successful motions automatically. A later documented version is the evidence for its wording.
- Show a language switch with a visible fallback. Compare versions within one language. Link NL and FR as parallel expressions, never as revisions of each other. Mark English paraphrases as editorial.
- When a paragraph moves or splits, show the relationship and its confidence. Unresolved alignment is a legitimate result. Disable the affected comparison and offer both originals.
- All actions must work by keyboard. Use visible focus, language attributes, a linear timeline alternative, descriptive source links and status text independent of colour. Reflow at 360 px and 200% zoom.

## 04 / System design

Use one Django application with PostgreSQL, a private document volume and a repeatable import command. Render a useful page on the server first. Mount one React component inside the comparison panel. HTMX owns the search, filters and evidence drawer outside that component. A URL is the shared source of selection state.

| Input | Processing and storage | Visible feature |
|---|---|---|
| Chamber dossier HTML | Python + lxml, XPath → Django meeting and document records | Timeline with separate meeting, filing and distribution dates |
| Bilingual PDFs | PyMuPDF layout blocks → reviewed language columns → project XML | Original page alongside each transcription |
| Legislative XML | Relax NG validation → XSLT → safe semantic HTML with stable fragment IDs | Selectable articles and paragraph citations |
| Two reviewed expressions | Python token comparison + reviewed provision links → PostgreSQL | React comparison with additions, deletions and moves |
| Amendment sheet and report | Django review forms → proposals, operations, targets and sponsors | Alternative wording and outcome drawer |
| Plenary HTML and roll calls | Python table parser + human identity resolution → PostgreSQL | HTMX speaker timeline and individual ballots |
| Published release | Django REST Framework → versioned JSON and XML export | Shareable evidence for reporters and research tools |
| Git changes | GitHub Actions + Docker Compose + Bash smoke test | Reproducible imports, migrations and deployment |

### End-to-end path

```mermaid
flowchart TD
    A["Dossier HTML and PDFs"] --> B["Python import and source snapshots"]
    B --> C["lxml and reviewed XML"]
    C --> D["XSLT provision reader"]
    B --> E["Meeting and vote extraction"]
    C --> F["Django review desk"]
    E --> F
    F --> G["PostgreSQL release"]
    G --> H["HTMX timeline and citations"]
    G --> I["REST API and React comparison"]
    D --> I
```

**Boundaries.** Start with a small project-specific XML vocabulary. [Akoma Ntoso](https://www.akomantoso.org/) is the candidate for a later standards export. Never label the custom XML compliant without validating that export. Use lxml XSLT 1.0 for the first rendering. Introduce Saxon only for a stylesheet that needs it. Defer NLP, Drupal, Java, graph databases and background queues until an identified task requires them. A later Drupal block could display published dossier metadata from the read API.

### Minimum XML contract

The following example models the reference in case A. It is an internal representation of a verified relationship, not an official XML source.

```xml
<expression xml:id="be55-3719-005-fr" xml:lang="fr" stage="chamber-adopted">
  <reference relation="identical-text" target="be55-3719-001-fr"
             target-page="3" evidence="A6" evidence-page="2"/>
</expression>
```

Validate IDs, language, allowed stage names and target attributes in the schema. Enforce target existence and cycle detection in Python. Require a reviewed reference before resolving it. The stylesheet turns resolved paragraphs into HTML with their original IDs. It must not access the network or local files.

## 05 / Data model and invariants

| Entity | Key fields and relationships |
|---|---|
| Dossier | jurisdiction, chamber, legislature, number, titles. Related Senate files get a separate external key. |
| SourceSnapshot | canonical URL, retrieved time, content digest, MIME, private path, rights note, parser version. Immutable. |
| Anchor | snapshot, page or meeting section, roll call, language, optional bounding box, excerpt digest. Keep printed and PDF page numbers separate. |
| Meeting / Event | chamber, body, date, session, sequence, date precision, event kind. A filing need not have a known meeting. |
| Expression | dossier, stage, language, source anchor, adoption event, optional reviewed reference to another expression |
| Fragment / Alignment | expression, local ID, hierarchy, label, order, original and normalised text. Edges connect fragments across versions with same, moved, split, merged or replaced relations. |
| Motion / Operation | scoped motion ID, base expression, ordered operations, target fragment or insertion position, payload, amended statute locator. One motion can address several articles. |
| Person / Role | stable identity, source spelling, dated affiliation, sponsor, co-sponsor, minister, rapporteur or speaker role |
| Intervention / Mention | speaker, meeting, sequence, language, evidence type, linked provision or motion, explicit or editor-inferred link |
| Decision / Ballot | meeting, target type and ID, outcome, local vote number, optional counts. Ballot stores person and choice with its own evidence. |
| Claim / Evidence | subject, relation, object, editorial status, linked anchors, reviewer, rationale and superseded claim ID |
| Release | immutable manifest of approved records, XML and source digests, public timestamp and correction history |

**Constraints to enforce in migrations and services**

1. Scope document numbers by chamber, legislature and dossier. Scope amendment numbers by dossier and filing series. Scope roll calls by meeting. Keep local IDs such as 071 as strings.
2. Allow multiple sponsors and multiple decisions on one motion. Decision targets include motion, article and whole bill. A withdrawal is an event without a ballot. Unknown counts are null. A recorded zero is zero.
3. Enforce one ballot per decision and person. Only reconcile named ballots when the source lists a complete roll call. When the tally includes all categories, verify the recorded total. Route discrepancies to review.
4. Keep an attempted operation distinct from an observed change. A reviewed link connects the two. A similarity score or matching wording alone cannot establish authorship.
5. Every public attribution and decision requires an inspectable anchor. Incomplete evidence may be published as an explicit gap. A correction produces a new release, leaving old links resolvable with a superseded banner.
6. Keep administrative dates and political events separate. Do not equate release date, enactment, commencement and repeal. Never infer absence or intent from a missing ballot.

## 06 / Ingestion, review and publication

**Start with a curated manifest.** Accept an allowlisted dossier URL or editor-supplied local source and a manifest identifying its language, stage and document type. No unrestricted public uploads. Verify access conditions for each source before scheduled retrieval or redistribution. Archive within permitted bounds and publish only necessary excerpts, metadata and source links pending review.

1. Fetch with timeouts, byte limits, redirect checks, low request rate and conditional requests. Record redirects and failures. Reuse unchanged bytes. On a changed digest, stage a new revision without replacing live evidence.
2. Decode HTML explicitly. Preserve accents and the source spelling of names. For PDF pages, order blocks within each column, retain coordinates and flag pages with unreliable text order. Route scans and uncertain OCR to manual review.
3. Classify each source before parsing. A table of contents, report, verbatim intervention, amendment instruction and final text perform different functions. For case A detect the cross-reference before running a diff.
4. Match fragments within the same language by explicit references, then heading, neighbouring provisions and text similarity. Require editorial confirmation for ambiguous, split and merged matches. Record renumbering separately from content edits.
5. Tokenise words and punctuation with offsets into the original. Apply conservative Unicode normalisation. Ignore layout whitespace in the comparison copy only. Use Python SequenceMatcher with autojunk disabled on individual matched paragraphs. Preserve deleted tokens. Verify that projecting the edit script onto either side reproduces that side.
6. Resolve names against the membership at the meeting date. Show unknown people as unresolved. Never merge by surname alone. Use explicit references to link debate passages, with a reviewer explanation for other links.
7. Stage results in a transaction. The review queue prioritises ambiguous identity, conflicting tallies, missing anchors, references and doubtful alignment. Show the reviewer both source and extraction. Require a reason for overrides.
8. Validate, preview and atomically publish a release. Record import counts and gaps by language and stage. Re-running the same manifest and parser must create no duplicate records.

**Responsible reporting.** State who tabled a change and who spoke about it. Internal drafting, lobbying, coalition negotiations and causal influence usually require independent evidence. Avoid rankings of political influence. Highlight when only committee summaries survive. Report corpus coverage before any count of actors or amendments.

## 07 / HTTP and repository contracts

| Route | Contract |
|---|---|
| GET /d/55K3719/ | Latest public overview. Resolve to a release and expose a permalink. |
| GET /r/1/d/55K3719/?lang=nl&from=001&to=005&motion=2 | Restore comparison and selected motion. Validate that both endpoints belong to the dossier and language. |
| GET /api/v1/releases/1/dossiers/55K3719/timeline | Ordered events with source IDs, precision, coverage and gaps |
| GET /api/v1/releases/1/motions/be55-3719-plen-2 | Proposed operations, separate decisions, sponsors, source links and known gaps |
| GET /api/v1/releases/1/compare?left=be55-3719-001-fr&right=be55-3719-005-fr | Return aligned fragments or an explicit blocked comparison with missing evidence. |
| POST /review/claims/{id}/resolve | Editor only. Require CSRF protection, reason and expected revision. Reject stale writes with 409. |
| POST /review/releases/{id}/publish | Publisher only. Validate and promote a staged release. Reject unresolved publication blockers. |

Example decision response, abbreviated for the pilot. Source aliases resolve to anchors in the same release.

```json
{
  "motion": "be55-3719-plen-2",
  "target": "proposed-constitution-art-7bis-new-paragraph",
  "sponsors": [{"name": "Sander Loones", "source": "A4:p4"}],
  "decision": {
    "meeting": "BE-Chamber-55-PLEN-304",
    "vote": "071",
    "scope": "motion",
    "result": "rejected",
    "counts": {"yes": 0, "no": 99, "abstain": 27},
    "source": "A5:section70"
  },
  "selected_ballot": {"name": "Sander Loones", "choice": "no", "source": "A5:071:no"},
  "changes_adopted_text": false
}
```

**Implementation layout.** Use Django apps sources, proceedings, legislation, review and reader. Keep comparison and resolution logic independent of HTTP. Store schemas and stylesheets under xml/, the React component under frontend/compare/, and minimal licensed or synthetic fixtures under tests/fixtures/. Do not commit unrestricted source archives or personal credentials.

### Proposed local development contract

These commands define the interface to implement. No application or deployed API accompanies this specification.

```bash
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py import_case fixtures/55K3719.yml --offline
docker compose exec web python manage.py check_case 55K3719
docker compose exec web python manage.py test
```

Use a multi-stage build for the React assets. Compose runs web and PostgreSQL, with a one-shot import service using the web image. Keep the public web process read-only on the source volume. GitHub Actions runs migrations on a clean PostgreSQL service, checks schema drift, tests offline imports twice and builds the image. Keep live source checks separate from deterministic CI.

Disable XML external entities and DTD loading. Escape excerpts and allowlist generated HTML elements. Limit PDF parsing resources. Protect administrative endpoints, use HTTPS and secure cookies, exclude draft data from public caches and log publication actions. Back up PostgreSQL, manifests and permitted source snapshots. Restore them together and verify a release permalink before deployment. Roll back by repointing the latest release.

## 08 / Acceptance tests

| Test | Expected result |
|---|---|
| A · /005 contains no repeated article text | Resolve /001 p. 3. Display zero adopted wording changes and two unsuccessful proposals. |
| A · withdrawal versus rejection | No. 1 has no vote. No. 2 shows 0 + 99 + 27 = 126. |
| A · role and chronology | Loones sponsors No. 2, votes no in 071 and abstains in 072. Gabriëls §71.03 appears after 071. |
| A · whole bill | 70 + 23 + 29 = 122. The displayed total can differ from 071. |
| B · committee and plenary | Three inserted paragraphs. Unanimity with unknown committee counts. Whole bill tally 126 + 0 + 0 = 126. |
| B · incomplete source chain | Show the verified report and published text. Disable unsupported exact redlining. Never invent co-sponsors. |
| Synthetic edit suite | Insert, delete, replace, reorder, renumber, split and merge. Reconstruct both inputs. A moved article must not appear as a fresh addition. |
| Failure cases | Cyclic reference, malformed XML, missing translation, duplicate surname and conflicting total each produce a review item without changing the public view. |
| Reproducibility | Identical import twice leaves counts and IDs unchanged. An amended source creates a new revision. Both public permalinks still resolve. |
| Reader accessibility | Keyboard-only navigation, narrow viewport, zoom, Back and copied URL restore the same selection. Status remains legible without colour or a graph. |

### Evaluation before scaling

Recruit one journalist, one law or policy student and one bilingual reader. Ask them to identify the sponsor's actual vote and locate the committee insertion. Alternate which task starts with the official documents. Measure time, errors, correct source retrieval and whether they distinguish a proposal from adopted wording. These are planned tests. No interviews have been conducted.

Proceed to a larger corpus only if at least two of three participants can independently verify both answers within three minutes each and nobody confuses failed wording with enacted text. Treat this as a usability gate, not evidence of market size. If people mainly copy citations, prioritise stable source links over graphs. If reviewers spend most of their time correcting PDF extraction, improve the import desk first.

## 09 / Delivery plan

Estimated focused solo effort, assuming hand-reviewed inputs. The earlier 62-hour estimate was too narrow for a reusable bilingual ingestion and review system.

| Milestone | Work and exit condition | Hours |
|---|---|---:|
| M0 · Evidence spike | Collect A, locate B, check rights, mark gaps and prepare two case manifests | 5–8 |
| M1 · Foundation | Compose, PostgreSQL, migrations, CI, minimal editor and repeatable A import | 9–13 |
| M2 · Vertical slice | XML reference resolution, XSLT reader, two proposed additions, distinct ballots, permalinks | 13–18 |
| M3 · Reuse | Import B through the same review desk, show committee insertion, test incomplete evidence | 9–14 |
| M4 · Comparison | React comparison, synthetic deletion and replacement tests, accessible list and language switching | 10–16 |
| M5 · Release | Usability checks, deployment, restore test, documentation and recorded walkthrough | 8–12 |
| **Total** | **Curated two-case pilot** | **54–81** |

**Application cut for 17 January 2027.** Complete M0–M2 first, about 27–39 hours. Demonstrate one fully traceable case, a review workflow and a synthetic successful text change clearly labelled as a test. Add B before expanding visualisations. Aim to freeze the demo by 13 January. Reserve the remaining days for evidence checks and application materials.

**First development ticket.** Load the A1, A2, A4, A5 and A6 source manifest into an empty database. Render the Senate wording and the adopted reference. Show the two failed additions with source links. Open vote 071 and follow the sponsor to vote 072. Re-run the import. Close the ticket only when the five source references, both vote totals, the withdrawal and the unchanged text pass automated checks.

**Defer** fully automated nationwide ingestion, a complete historical legal consolidation, general speech search, hypothetical merged laws, influence scores, AI stance classification and a separate CMS. Before promising generality, try a third dossier containing a successful deletion or substitution. Neither real case in this draft tests that operation.
