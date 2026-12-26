# Proposal

## Why

Three follow-ups of work item 19 that the measurements of 25 December 2026 left open:

- The comparison marks a word as changed when one printing breaks it at the end of a line and the other prints it
  whole, wherever the PDF holds a soft or non-breaking hyphen at the break ("discrimi" + soft hyphen + "nerende"
  against "discriminerende") or the other printing keeps a hanging hyphen ("netwerk- en" against a line that ends in
  "netwerk-"). Nothing changed in the text, and the page says something did.
- Some PDFs are stored with a heading and the article under it in one block ("HOOFDSTUK 1 / Algemene bepaling /
  Artikel 1 / ..."), while the other version stores them apart. The comparison then pairs a whole block with a
  heading, and unchanged text is counted as reworded, removed and added.
- A bill that has just appeared has no text: the nightly refresh reads the texts of a dossier only when it lists an
  adopted text, so the main document of a pending bill waits for someone to run the bulk text step by hand.

## What Changes

- The comparison reads the **stored line ends** of each paragraph, as evidence and for the comparison only:
  - a word broken at a stored line end is compared as the other version prints it, when the other version prints it
    one of the two ways such a line end can be read (one word, or a hanging hyphen and the next word). Dutch and
    French alike; the same in both directions;
  - a stored block is divided before a line that holds only an article number and before and after a line that holds
    only the number of a chapter, title, section, subsection or book.
- Both versions are still **shown as printed**. What was set aside is **counted and stated**: on the comparison, in
  the stored counts of a dossier, in the coverage figures of the overview, and in the working copy's JSON.
- A paragraph whose only difference is a word broken at a line end is unchanged in the counts; one that differs only
  in its article number and such a word is renumbered.
- The comparison version becomes `diff-0.3` and the counting version `summary-0.3`. Stored counts made by the older
  versions are not shown until the count command has run again.
- A **release** holds its paragraphs without line ends, so neither rule applies to the comparison pinned to a
  release; its page says so. The working comparison does not offer a release as its permanent address when it read
  anything from the line ends.
- The pages and the README state what is still not recognised, with the measured share: several paragraphs, a list or a quoted text that
  one printing stores as one block and the other as several, and a paragraph cut by a page break whose continuation
  starts with a capital letter or a digit.
- The **refresh** obtains and reads the main document of a dossier that lists no adopted text and holds no text,
  under the same limit of requests and the same failure rules as its other texts, and records the stored text as a
  "text stored" event.

Nothing is fetched by this change itself; no stored text, no stored page and no release changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `text-compare`: a word broken at a stored line end and a heading printed inside a stored block are read from the
  stored lines; what was set aside is counted on the page; the stated limits change.
- `change-overview`: the stored counts hold how many broken words were set aside and how many places were divided;
  the limits beside the counts and the coverage figures say so.
- `releases-api`: the comparison under a release does not read line ends and says so; the working comparison offers a
  release only when it read nothing from line ends; the working copy's change counts carry two more keys.
- `scheduled-refresh`: the main document of a dossier without an adopted text is read when it holds no text.

## Impact

- Code: `legislation/diffing.py`, `legislation/pdftext.py`, `legislation/models.py` (two columns on the stored
  counts, one migration), `legislation/bulktexts.py`, `reader/views.py`, `reader/changes.py`, `releases/frozen.py`,
  `releases/export.py`, `sources/refresh.py`, five templates.
- Data: `build_change_summary` must be run again for each legislature after the migration; until then the pages say
  the counts are being made again.
- Addresses: a comparison address that names `engine=diff-0.2` answers "not found" with an explanation, as the
  existing rule for another engine version says. This includes links to one change that were copied before.
- JSON: the working copy of a dossier gains `line_ends_set_aside` and `heading_cuts` in each entry of
  `change_summary`. The JSON of releases does not change by a byte.
- Operation: a refresh run may now ask for one more file per pending bill it writes; the limit of requests per run is
  unchanged.
- No new dependency.
