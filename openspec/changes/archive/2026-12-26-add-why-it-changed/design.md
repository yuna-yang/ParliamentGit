## Context

Legislature 56 on 2026-12-26 (copy of the local database): 1,698 main documents of bills with stored text, 350 dossiers with a comparison, 504 documents listed as committee reports for 339 of them, of which 18 had been fetched in a trial through the bounded fetcher (18 requests, 09:35–09:38 local time, with `legislation.bulktexts.read_document`, the function `import_reports` calls) and 2 more by `import_reports 56 --limit 2` (11:05).

What the print shows:

- A government bill prints, in this order, the memorandum (MEMORIE VAN TOELICHTING / EXPOSÉ DES MOTIFS), the commentary on the articles (TOELICHTING BIJ DE ARTIKELEN / COMMENTAIRE DES ARTICLES), the preliminary draft (VOORONTWERP VAN WET), often an impact analysis, the opinion (ADVIES VAN DE RAAD VAN STATE NR. … / AVIS DU CONSEIL D'ÉTAT N° …), the bill (WETSONTWERP) and annexes. A members' bill prints TOELICHTING / DÉVELOPPEMENTS, sometimes a commentary, and WETSVOORSTEL.
- The cover prints the kind of document in the words of the bill's heading, so the first page opens no part.
- The Council of State heads its remarks on the memorandum "Memorie van toelichting" in lower case: only headings in capitals open a part.
- The typesetting leaves a bookmark on the first page of every source file of a government bill: `…_AVP`, `…_RVS`, `…_PRJ`; the memorandum's bookmark stands on the cover.
- Reports print parts under Roman numerals ("III. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN"), article headings, and vote sentences ("Artikel 5 wordt eenparig aangenomen.", "Amendement nr. 3 wordt verworpen met 10 tegen 4 stemmen."), then "De rapporteur," and sometimes a note of the legal service with article headings of its own.
- 95 main documents print article headings in their memorandum with no commentary heading above them.

## Goals / Non-Goals

**Goals:** a passage beside a changed paragraph only when the document prints it under that paragraph's article number in the numbering of the version compared; everything else listed and counted; every reading deterministic, versioned, stored with origin "software", and cross-checked where a second source exists.

**Non-goals:** saying why a text changed; tying anything by wording; translating the draft's numbers into the bill's; reading results from vote sentences; reading hearings or the general discussion.

## Decisions

1. **Headings only, never wording.** A passage is what stands from an article heading on a line of its own to the line before the next heading of its language (or a division heading, or "* * *"). A heading inside a sentence is none: the line after it must not run on in lower case, the line before it must not end with a comma or a hyphen. Alternative rejected: similarity of the passage to the changed paragraph (it would tie remarks on one article to another that quotes the same act).
2. **Ranges.** "Artikelen 5 tot 9" names 5 to 9; a range between numbers that are not whole ("5/1 tot 5/4") is its two ends only and says so (`ends_only`).
3. **The article of a paragraph** is taken from the earlier version: the heading that opens it ("Art. 5. De Koning …") or the last one before it; a division heading ends it. A paragraph the later version adds gets nothing.
4. **Numbering basis per part** (`legislation.discussion`):
   - commentary: the bill of the same document, when the document prints exactly one commentary and one bill heading; otherwise uncertain;
   - opinion: always "numbers of the preliminary draft". Shown beside the bill's paragraphs only when the document prints one draft, one opinion and one bill, and the draft and the bill print the same number of articles in both languages, divided alike over their chapters where both have chapters. **This does not prove that each article kept its number** (an article could be split and another merged); the note says so, the page names the numbers as the draft's, and the inspector says that "article 2 of the preliminary draft need not be article 2 of the bill". On legislature 56: 53 opinion parts with passages shown, 98 listed only. The detection is conservative: of the 16 disagreements of the cross-check, 8 are draft headings the headings reader finds on more pages than the bookmarks, which makes the document print "more than one draft" and its opinion listed only, and 5 are drafts it does not find (again listed only);
   - report: of the plain type VERSLAG; first reading or no reading named and no adopted text before it: the dossier's single main document; second reading and exactly one "ARTIKELEN BIJ 1E STEMMING AANGENOMEN" before it, which is the last adopted text before it: that document; the first page and the dossier page naming different readings, an AANVULLEND VERSLAG, or anything else: uncertain.
   Only a part with a basis document stands beside a change of a version printed in that document; the passages of the others are listed on the Discussion page and counted (3,825 of 17,205 on legislature 56).
5. **Vote sentences** are kept as printed with what they name first (article, amendment, text, unnamed); a sentence about the whole text stands under no article. No result is derived and nothing is joined to an amendment.
6. **What is not read is said.** A main document without any known heading is refused; article headings in the memorandum outside a commentary are counted ("part"); a report with article headings and no part headed as their discussion is refused; headings behind the signature are counted. `import_reports` exits with an error for refused and partly read reports.
7. **Computed on the page, counted by a command.** The line under a paragraph is computed when the comparison is asked for (one query per comparison). Measured on the three largest comparisons (Dutch, 1,058 to 1,202 paragraphs): 56K909 2.68/3.29 s without and 2.80/3.01 s with the lines (435 lines), 56K1405 1.31/1.35 s and 1.48/1.27 s, 56K743 1.35/1.43 s and 1.38/1.34 s: within the noise, so nothing is precomputed for the page. The overview needs counts for 350 comparisons at once, so `read_discussion` stores them (`DiscussedCount`), kept current by the versions of the code and the time of the last reading.
8. **Cross-check.** The bookmarks of the PDF answer where the draft, the opinion and the bill start; they share only the file with the headings reader. The memorandum's bookmark stands on the cover and the commentary has none, so this check says nothing about the commentary or the reports.

## Risks / Trade-offs

- A heading printed in an unusual form opens no part, and the part before it runs on: the cross-check shows it for government bills; members' bills have no second source.
- Passages may start or end a few lines off (two columns, page breaks); every page says so and links to the PDF page.
- The 30 reports to be read by hand before anything is shown (plan, row 28) have not been read; the pages carry the software warning.

## Migration Plan

`legislation.0010` (four tables), `crosscheck.0003` (a choice). After deployment: `read_discussion <legislature>`; optionally `import_reports <legislature> --dry-run`, then the run, then `read_discussion` again.
