## Context

`legislation/stagefinder.py` bounds a bill's text by printed marks and refuses a document when a mark is missing. The full legislature added layouts; the second review showed that a wrong boundary is worse than a refusal, because the comparison page then reports differences the documents do not have.

## Decisions

- **Cuts inside a block are limited to where the mark can stand.** The formula can only be cut in the first six blocks of a main document's version and the closing line, date or signatures only in the last four; adopted texts are never cut. `TextStage.paragraphs()` passes the position. This is what stops "Assentiment est donné à ..." in the middle of a bill from being cut; the pattern itself now also requires the comma and a full date.
- **Place and date alone count only with the King's name after them** (within three blocks) or as a sentence of their own at the end of a block, because an article can end with "gedaan te Brussel op 29 maart 2023".
- **The second language's closing line is looked for up to the King's name**, at most six blocks on, instead of in a window of three: a last French article of three paragraphs stood between the two lines.
- **Part of a bill is refused, not shown as a partial version.** A comparison of articles 65 to 74 with the whole programme law reports 1,134 deleted paragraphs. Showing parts properly needs a notion of a partial version in the comparison; that is not built here.
- **Split bills: the first document is taken as the continuation.** In the two dossiers seen (56K0743, 56K1236) the document with the lowest number holds the bill that keeps the original subject. This is a rule from two cases and is stated as a limit.
- **A length check on the result** (Dutch against French paragraphs, more than a fifth and more than three apart) refuses what the marks let through. It fired on no document of legislature 56 after the fixes; it is there for layouts not yet seen.

## Not changed

- Headings that one printing runs into the first article and the other prints on lines of their own still show as added or removed rows; that is in the comparison (`legislation/diffing.py`), shared with the curated cases, and is left for a change of its own.
- Where the French column quotes the Dutch wording of a law, the quoted text is read as Dutch and appears twice in Dutch; that comes from the per-block language of the text step.
- A block without a determinable language appears in both languages.
