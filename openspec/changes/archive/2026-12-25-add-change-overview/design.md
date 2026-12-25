# Design

## Context

`reader.views.compare_context(dossier, params)` already produces the comparison of two versions in one language: the paragraph rows, their counts (`equal`, `changed`, `inserted`, `deleted`) and, when the later version only points to the earlier one, the statements that say so. Versions (`TextStage`) are never edited in place: a case import and the finder both delete a dossier's versions and store them again. Opening one comparison costs up to half a second, so 350 dossiers in two languages cannot be compared inside a page request.

## Goals / Non-Goals

**Goals:** counts a reader can check by opening the comparison; coverage stated before any figure; nothing shown that the current versions and code did not produce; the same figures on the page and from the command line.

**Non-Goals:** a second comparison engine; recognising moved paragraphs; a percentage, score or ranking; survival curves or charts; anything per member or per party; checking the comparisons (a person does that, from the sample checklist).

## Decisions

**Counts come from `compare_context`, nothing else.** The builder calls it with the dossier's first and last version and a language and stores `counts`. Unchanged = `equal`, reworded = `changed` (paired because at least half alike), removed = `deleted`, added = `inserted`. When it returns the pointer statements, the row is marked "same text by statement" and holds the paragraph count with three zeros. When it returns an error (no text in that language in both versions, a version that can no longer be located), the row holds that sentence as the reason and no counts, so the page can say why instead of "not yet".

**Renumbering (added after reading sampled comparisons).** Adopted texts print "Art. 61 (vroeger art. 51)" on a line of its own. The comparison joined a bare "Art. 51" to its paragraph but not this form, so each such heading was an added paragraph (1,024 in the Dutch comparisons of legislature 56) and the article under it looked removed or unpaired. The heading rule of `legislation/diffing.py` now accepts the note ("vroeger art. N", "ancien art. N", also "partim", and "nieuw"/"nouveau"), which changes what the comparison page shows too, so the engine version went from diff-0.1 to diff-0.2. A paired paragraph whose words are equal once the opening article number and note are taken off is counted as "only renumbered": kept inside reworded (the comparison page shows it as changed), shown in its own column, and left out of the order by changed paragraphs. Alternative considered: hiding the number change in the comparison itself; rejected because the existing rule says a change of an article number is reported.

**Which two versions.** The first and the last of the dossier, the comparison page's own default. For a dossier whose main document gave no version the first is an adopted text; the block and the table name both versions and say that the counts do not start from the text as introduced, and coverage counts how many comparisons start from the main document.

**One row per dossier and language** (`legislation.ChangeSummary`), with foreign keys to the two versions (cascade) and the three code versions that shaped the result: the comparison engine, the finder of the running code (its `own_text` trims detected versions when they are read) and the summary builder. Because versions are replaced, never edited, a rebuild of a dossier's versions removes its rows; a code change leaves rows that no longer match the running versions. Readers (`ChangeSummary.objects.current()`) filter on the running versions, so an outdated row is never shown; the command writes a row only when none is current. Alternative considered: a digest over the versions' anchors and texts instead of foreign keys; rejected because it would have to be recomputed on every page to be trusted.

**Type of a dossier** is the type label printed for its main document; when a dossier lists main documents of both houses, the Chamber's own with the lowest number. `WETSONTWERP` is glossed "government bill" and `WETSVOORSTEL` "member bill" beside the label as printed; every other label is shown as printed only.

**Where bills stop is computed per request** from one query over the dossiers of the legislature (about 2,000 rows) and grouped in Python: grouping JSON lists in SQL differs between SQLite and PostgreSQL, and the median has no portable SQL form. The status is the list of labels as printed; an empty list is "no status printed" and nothing is inferred for it. The median includes every dossier that has both dates; dossiers whose vote is dated before the printed submission date are named under the table.

**Every count opens a list** by reusing the start page with new filters: `status` (repeated, in printed order), `type`, and `has` (repeated: `submitted`, `chamber_vote`, `law`, `gazette`). A single hyphen stands for "none printed". An unknown `has`, `sort` or `lang` value is answered with 400 rather than ignored, so a mistyped link cannot show a longer list than it claims.

**Sorting.** The table is ordered by dossier number unless the reader asks for "most paragraphs reworded (not counting renumbered only), removed or added first"; the counts stay separate columns and no share is computed.

**Sample without a random generator.** Dossiers are ordered by the SHA-256 of `seed:code` and taken per type of bill in proportion to the type's size (largest remainders), so the draw is the same on every machine and Python version. The command refuses to overwrite an existing checklist.

**Where the code lives.** The table is in `legislation` (it describes versions). The builder, coverage and sample are in `reader/changes.py` and the commands under `reader/`, because they call `reader.views.compare_context`; `legislation` does not import `reader`.

## Risks / Trade-offs

- Counts inherit every limit of the comparison (a move is a removal plus an addition, footnotes compared, annexes left out) and of the finder (a version may start or end in the wrong place: in the comparison with the most added paragraphs, 56K963, the adopted version runs on into an annex). Paragraphs are the blocks read from the PDF, so where one printing runs a chapter heading, article number and sentence together and the other sets them apart, unchanged text is counted as reworded or added (seen in 56K1754; in 14 of the 286 Dutch comparisons made word by word the mean paragraph length of the two sides differs by more than half). Mitigation: the limits are printed beside the counts, the overview opens with the statement that no editor checked the software-found comparisons, and the sample checklist exists.
- A government bill amended by the government looks the same as one amended by members. Mitigation: the wording never names an actor.
- After `find_versions` or `import_texts` the counts of the touched dossiers are gone until `build_change_summary` runs again; coverage shows how many comparisons have no stored count.
- The start page's status filter compares a JSON list for equality; covered by a test that runs on PostgreSQL in CI.

## After the independent review (2026-12-25)

**The counts are no part of a release.** They were first added to `export_dossier`, which is also what `publish_release` hashes. A count row is deleted whenever a dossier's versions are stored again and carries the time of the run, so counting again made an unchanged dossier publishable as changed. `releases.export.change_summary` now gives the counts on their own and only the working-copy view adds them. Alternative considered: keep them in the export without the time; rejected because the block would still come and go between an import and the next count run.

**An opening "Artikel N" is a heading only when no lower-case word follows it.** "Artikel 12 van dezelfde wet wordt opgeheven." opens with a reference, and a change of that number is a change of wording. One rule (`legislation.diffing.heading_length`) serves "only renumbered" and the search for the last article below.

**A version that runs on into an annex is not counted.** The finder ends a version at the annex headings it recognises; a bare "Bijlage" after the last article of 56K963 was not one, and 1,293 paragraphs of a table were counted as added. The counting step now looks at the paragraphs it compared: a paragraph that opens with "Bijlage(n)" or "Annexe(s)", is not a sentence and has no article after it means the version runs past the bill's text, and the row stores that reason instead of counts (four dossiers of legislature 56). Not applied to versions an editor declared or to a latest version that is the same text by statement. Alternative considered: cutting the version at the heading and counting the rest; rejected because the comparison page would then show other paragraphs than the counts describe, and moving the end of a version is the finder's work, which another branch is changing. An annex without such a heading, or with articles of its own, is still counted as text; the pages say that annexes are meant to be left out, not that they are. The counting version went from summary-0.1 to summary-0.2.

**Filters and order.** The start page refuses what it cannot apply (an unknown milestone, an oversized value) and answers a status or type that no dossier prints with an empty list; the specification said otherwise and was corrected. Ordering the table by changed paragraphs on request is an order of rows, not a score or a ranking of people or parties.

**Commands.** `build_change_summary` stops for a legislature of which nothing is stored, before it opens a log. `sample_comparisons` tells apart: nothing stored, nothing found by software, counts missing.
