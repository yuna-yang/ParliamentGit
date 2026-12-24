## Decisions

**Marks, not similarity.** The finder uses only what the Chamber prints: the heading that opens the bill inside the main document (`WETSVOORSTEL`, `WETSONTWERP`, `VOORSTEL VAN RESOLUTIE`, after the first page; for a members' bill the last one printed, for a government bill the one before the King's closing line, because tables further on repeat the words), the first article or first division, the address `De Kamer van volksvertegenwoordigers,` for a resolution, the King's `Gegeven te ...` line that closes a government bill, and `Brussel, <date>` that closes an adopted text. It does not score candidate passages, so a wrong answer needs a wrong mark, not an unlucky score.

**Refuse rather than guess.** No heading after the first page, no article right after a members' bill's heading, no `Gegeven te` line, a kind of main document not in the table, more than 4,000 blocks, or more than half the blocks without a determinable language (tables): no version for that document, and the reason goes to the text step's log line for that document and to the output and log of `find_versions`.

**Same text by the document's own words.** A plenary text often prints only "is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)". The finder takes the document number from that sentence (it may run into the next block when two columns were read as one), requires exactly one other document of the same dossier, and stores a pointer with the sentence's block as evidence. The stored cross-references are not used: they recognise only one printed form.

**One record type.** A detected version is a `TextStage` with `origin="detected"`; the comparison, the change inspector and the trace through versions work unchanged. Keys are `d<document number>`.

**When they are rebuilt.** In the transaction that stores a text, in a bulk page refresh (which used to delete all versions of the dossier), and by `find_versions`. All three are deterministic over the stored texts.

**Text inside a block.** The PDFs often print the royal formula and the first article, or the last article and the King's closing line, as one block, and a version is a run of whole blocks. So a detected version is read through `own_text()`: it cuts a block at "Gegeven te"/"Donné à", cuts what precedes the first article in a block that begins with the King's name, and drops a bare date in a main document (the Dutch date of a members' bill can stand before the French column). Editor-declared versions are read unchanged.

**Annexes and the address.** A bill's annexes follow the King's signature, outside its version, so an adopted text's version also stops at its first annex heading; the page says annexes are left out. The address "De Kamer van volksvertegenwoordigers," is skipped: its small capitals are read differently per document and would show as a change in every resolution.

**Names.** A version is named in English from the Dutch words on the cover (committee, plenary, second reading, royal assent, Senate), like the names an editor gives; an unreadable cover gives "Adopted text".

**Known imprecision, stated on the page.** Footnote marks and footnotes at the foot of a page are inside the compared text; a date printed in one block with the last sentence stays; a block whose language could not be determined is part of both languages. The page says the versions were found by software and may be a few lines off.

## Measured

On the 57 dossiers of legislature 56 whose texts are stored (177 documents, 2026-12-24): 164 versions in 55 dossiers, 44 of them pointers; 52 dossiers have two or more versions and their comparison pages answer in both languages, the slowest in half a second. No version for 13 documents: four that say their text is the same as a document in which none was found, four main documents of kinds not handled (two budgets, a committee of inquiry, a revision of the Constitution), four adopted texts that are tables or too long, one statement naming no single document. An independent review on these texts found, among 34 points, a French last article dropped in seven government bills, one bill starting at its third title, and three bills refused because the heading's words are printed again later; all are fixed and tested, and the 14 government bills now start and end at the same articles in both languages.

## Not done here

Other kinds of main document (budgets, revision of the Constitution, rules of the Chamber, committees of inquiry); amendments and votes for these dossiers; French labels for versions.
