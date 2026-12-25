## Context

`import_texts` (work item 16) stores the main document and adopted texts of bulk dossiers; `build_amendments` reads amendment sheets for case files only. The trial of 2026-12-25 fetched 20 sheets of legislature 56 (20 requests): one-amendment sheets by a member, sheets of the government, the two largest sheets of the programme law (56K0909, 24 and 69 amendments), a budget sheet, sheets with sub-amendments and withdrawn amendments.

What the trial showed about the print:

- Legislature 56 prints Dutch left and French right; legislature 55 the other way round. The language detected per block is wrong for short blocks ("Art. 3"), so the reader works per column side and takes the language of a side from its heading ("Nr. N van" is Dutch, "N° N de/du" French).
- A government sheet prints one amendment as one merged block per column; a members' sheet prints one block per element. The reader therefore works on lines, not on blocks.
- Headings are misprinted in real sheets ("N 12 de", "Nr° 120 de"), and a wrapped line of running text can look like a heading ("nr. 20 van 20 juli 1970"). A heading needs a capital N and no digit after the preposition.
- Under a heading a sheet prints lines in brackets: "(subamendement op amendement nr. 3)", "(ingetrokken)", "(in bijkomende orde)". They are stored as printed (role `marker`); only withdrawal and the number of the amended amendment are also stored as fields.
- Justifications are headed VERANTWOORDING, TOELICHTING or JUSTIFICATION, sometimes with more on the line ("VERANTWOORDING (AMENDEMENTEN 5 TOT 9)").
- Some amendments cannot be read as text at all: a table of budget figures, a chart legend across both columns, a four-column signature block of an annexed agreement.

## Goals / Non-Goals

**Goals:** every sheet of a legislature read by one resumable command; nothing shown as read that the reader could not place; the refusal rate measured and published; amendment lines in the comparison without making it slow.

**Non-Goals:** outcomes, votes, persons, rebuilding tables, reading the Senate's sheets, review items for bulk sheets.

## Decisions

1. **Refuse per amendment, then per sheet.** An amendment is the unit a reader cites, so one bad amendment does not discard a sheet of 69. A not-read amendment keeps its heading (and the bracket lines under it) and nothing else: showing half of its text would be a guess about where the rest belongs. Alternative considered: keep what was placed and flag the rest; rejected because a paragraph under the wrong heading (justification shown as proposed wording) is the error this project exists to avoid.
2. **Failure kinds are closed and each has a sentence.** duplicate number, unrecognised words in brackets in a heading, no target line, heading in one language only (which also refuses the amendment printed beside the missing heading), a line that looks like a heading and was not read as one, empty amendment, the amendment before a gap in the numbering, withdrawal or sub-amendment marker in one language only, table, text across both columns, unknown line in capitals, quotation mark that closes what the instruction did not open. A gap in the numbering of a sheet (number 14 followed by 16) is noted on the sheet, and the amendment before the gap is not read: a heading the reader missed would have left that amendment's words under it. A sheet that really skips a number so loses one amendment; that is the price of not guessing.
3. **The quotation rule is checked per instruction, not per line.** A first version refused every line with more closing than opening marks; on the trial that refused 44 of 220 amendments, nearly all wrongly (a quoted phrase wrapped over two lines). Counting marks over the whole instruction of one language refuses 2 of 220, both real misprints (56K0909002 no. 15, 56K1378041 no. 159).
4. **Origin on the amendment and on the sheet's reading.** `Amendment.origin` mirrors `TextStage.origin`; `SheetReading` (one per sheet) records that the sheet was read, by which reader, and why nothing was found when nothing was. Without it a sheet read with zero amendments would be read again on every run and could not be told from one not read yet.
5. **One hook in `read_document`, no copy of it.** `bulktexts.read_document(..., after_text=...)` runs a function in the storing transaction instead of the version finder. The fetch, archive, size and lock rules stay in one place. The version finder is not run for a sheet: it deletes and recreates versions, which would drop the stored paragraph counts.
6. **`--limit` counts sheets that are not up to date**, so a run of `--limit 50` after an interrupted one does 50 more.
7. **The command fails when anything was not read.** A partly read sheet is a result to look at, not a success; the log names each amendment and reason. Reaching `--limit` is not an error.
8. **Matching is computed on request, with a prepared index.** `matching.ProposedIndex` holds the proposed wording of a dossier's read amendments once; a paragraph is first bounded by length and by letters in common (counted once per text) before the full comparison runs. The rule and its version (`match-0.1`) are unchanged. Measured on 56K0909 (92 amendments read, 349 proposed paragraphs in Dutch, 1,196 paragraph rows of which 436 are changed or added with words): applying the rule as it stood to every change takes 31.3 s of processor time, the prepared index 0.62 s, and both match the same 23 paragraphs; the whole comparison takes 1.64 s without amendment lines and 2.09 s with them. On 56K0963 (5 amendments read): 0.97 s and 1.00 s. Precomputing was not needed; stored matches would also need invalidating on every re-read of a sheet or a version. The change inspector alone prepares the index and matches one change.
9. **Sponsor rows keep the narrow link** (exactly one listed author of the sheet with that family name), for software-read sheets too; no party is added: the page prints the heading and the signature lines as printed.
10. **Refresh:** `texts()` also walks the dossier's sheets, after the version documents so that a budget that runs out leaves the versions in. The event is the existing "text stored". A new event kind would need a migration and a rule for re-reads; left out.

## Risks / Trade-offs

- A paragraph can still stand under the wrong heading inside a read amendment (an instruction that continues after the quoted wording is one case the reader handles; an unquoted proposed text is stored as instruction and so never matches). → The page says so in its warning; the official PDF is linked from every amendment.
- A stock phrase ("de dag van de bekendmaking van deze wet in het Belgisch Staatsblad") matches several amendments under the 24-character rule. → The line and the page note say a match shows where wording was proposed, and that a stock phrase can match several.
- The trial is 20 sheets chosen to be varied, not a random sample; the refusal rate of the full run may differ. → README gives the trial figures as trial figures; the full run prints its own.
- Migration `legislation.0007` may collide with a migration of the same number from work item 23. → Whichever merges second adds a merge migration (`makemigrations --merge`).

## Migration Plan

`migrate` adds `Amendment.origin` (existing rows: "editor"), `Amendment.not_read`, `Amendment.parent_number`, two part roles and `SheetReading`. Then `import_amendments 56 --dry-run`, then the run. Rollback: the migration is reversible; rows read by software can be removed by deleting amendments of origin "software" and their sheet readings (texts and snapshots stay).

## Open Questions

- Whether a human reading of a sample of software-read amendments (as done for comparisons) should be drawn before the amendment lines are relied on; the spot check so far is the 20 trial sheets.
