## Context

Survey of 2026-12-29, read only, over the 4,118 archived PDFs (92,096 pages; PDFium text and bookmarks):

- Exactly one file, 56K1538001, has a second half that reads as the first (0.9948 of the words, page for page). The
  next highest file reaches 0.63 (56K1127008, 4 pages).
- Its bookmarks: after the parts of copy 1, a top-level bookmark "56K1538001" at page 165 whose entries repeat the
  parts of copy 1.
- 56K1471004, a committee report, also has a top-level bookmark that is the bare document code, at page 13; the text
  there is an annex with another committee's advice (its halves share 0.22 of their words). 56K1897001 has a bare-code entry with no page.
- The two copies of 56K1538001 are not byte for byte the same text: line and page breaks differ, most on pages 18 to 21
  (least alike page: 0.84 of its words).

## Goals / Non-Goals

**Goals:** store the first copy once, say so, keep the check independent, lose no page of a file that is not doubled.

**Non-Goals:** a second copy with another number of pages; a file holding a document three times; repeated parts
inside a document (an annex reprinting articles stays).

## Decisions

1. **The words decide, at the halfway page.** The second copy of a file holding its document twice page for page
   starts at page n/2 + 1 (n even). It counts when (a) the words the two halves share, page against page, are 0.95 or
   more of the words of the longer half, (b) every page shares at least half of its words with its counterpart, and
   (c) each half holds at least 100 words. Rule (b) keeps a file whose second half differs on whole pages, which 0.95
   over 164 pages would let pass.
2. **Bookmarks do not decide.** The plan of the item names them as a second sign. On their own they would have cut
   pages 13 to 32 of 56K1471004; together with the word rule they add nothing, as the word rule needs the two copies
   page for page, which puts the second at the halfway page. So no bookmark is read by the first way, which also keeps
   the bookmarks for the check's side alone.
3. **The rule runs on the extracted blocks**, in `store_text`, so that bulk imports and case files share it and the
   extractor keeps its interface. Words are those of body and running blocks; the reasons of not-text blocks are no
   words of the document.
4. **Record.** `DocumentText.page_count` is the number of pages stored (164); `second_copy_page` (nullable) is the page
   the second copy starts on (165). The sentence of the note is made from it in one place. The alternative, keeping
   the file's page count and leaving empty pages in the XML and the downloads, would have to be explained in every
   consumer.
5. **The check's own confirmation.** `rules/text.py` compares PDFium's words of the two halves in their order
   (difflib's matching blocks, page against page), with its own constants; the not-text areas of copy 1 are left out of
   both copies. It asks for the same shares (0.95, 0.5 a page), and PDFium's page count must be twice the pages stored.
   Not confirmed: disagree. It does not look for a second copy the record does not name: a text stored twice is no
   misreading of the file.
6. **PDFium readings of the checks** take the first copy: bookmarks of pages before the second copy, and the sheet
   heading counter on the first copy's pages.

## Risks / Trade-offs

- A corrected reprint appended page for page with fewer than 5% of the words changed and no page changed by half would
  be taken as a second copy. The linked PDF holds both, and the note says which pages are not stored.
- A second copy with one page more or less is not found; both copies are stored, as before.
- A reference to a page of the second copy reads "no such page". No stored document prints one that we know of.

## After review

The shares alone took two amendments with one long justification for copies. The rule and the pdf-text check now also
ask for the same text in both halves (letters, figures and numbers over each half; the same order on a page that holds
its counterpart's; no page with numbers both added and missing, or two numbers exchanged between pages
would pass), and the sheet heading count tests the headings of both halves before it leaves one out. Equality page
by page was not possible: on 11 of the 164 page pairs of 56K1538001 some text stands on a neighbouring page. The specs in
`openspec/specs/` state the rule as it is.
