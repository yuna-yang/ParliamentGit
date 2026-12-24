## Context

55K3469 differs from the pilot case in every way that matters: a 60-page government bill whose document 001 also holds the memorandum, the preliminary draft, the Council of State opinion and a coordinated text; one amendment signed by seven members ("Mme Creemers et consorts"); a committee text that differs from the bill; a unanimous final vote (126–0–0, vote 14 of sitting 272) and no amendment voted in plenary.

## Decisions

1. **The timeline is a view, not a model.** It is computed from records that already carry their sources. Sorting is by date, then by kind of record (milestone, document, procedure, plenary), then by position in the report.
2. **No merging.** The dossier page's "Chamber vote" date and the plenary report's vote on the same day are two entries, because they are two records and can disagree.
3. **Whole-document references** get no page attribute in the XML (the schema makes it optional) and link to the document page. As pointer evidence they are accepted when they name the target version's document.
4. **Paragraph normalisation is applied to both versions alike, before alignment, and only in the comparison.** Stored blocks and the document pages stay as extracted. Rules: (a) a block that is only an article number joins the next block; (b) a block ending without closing punctuation joins a following block that starts with a lower-case letter. Without (b) the first comparison of the real bill showed four paragraphs as "removed" that were only cut by page breaks.
5. **The comparison does not say why text changed.** For 55K3469 the nine added Dutch paragraphs are the nine paragraphs of amendment 1; the page shows the additions and the amendments page shows the amendment, and the reader connects them. Committee votes are not read, so the application does not state that the amendment was adopted.

## Risks / Trade-offs

- Rule (b) can join two list items when the first lacks its final punctuation and the second starts in lower case. Both versions get the same treatment, so this cannot by itself create a reported difference, but it can make one paragraph of two.
- The bill's text run in document 001 is the editor's reading of a long composite document; the manifest records the reasoning.
