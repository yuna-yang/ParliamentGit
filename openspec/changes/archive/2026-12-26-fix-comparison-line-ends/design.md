# Design

## Context

See proposal.md for the motivation. What shapes the approach:

- A stored block (`TextBlock.text`) keeps the printed line ends as "\n". Everything the site shows and compares is
  `flow(text)`, which joins the lines with a space, and without a space after a line that ends in the ASCII hyphen.
  The line ends are therefore the only stored evidence of where a printing broke a word or set a heading on a line of
  its own. A release froze `flow(text)` only: it holds no line ends.
- The comparison already ignores a hyphen between two letters, so "iden-" / "tique" (ASCII hyphen at the line end,
  joined by `flow` to "iden-tique") compares as "identique". Two cases are left, both measured on the local copy
  before any rule was written (350 comparisons of legislature 56, engine diff-0.2):
  - some PDFs hold U+00AD (soft hyphen) or U+2011 (non-breaking hyphen) where a hyphen is printed at a line end.
    `flow` puts a space after it, so the block reads "discrimi nerende";
  - a line that ends in "netwerk-" before "en informatiebeveiliging" is joined to "netwerk-en", while the other
    printing holds "netwerk- en" in one line.
  Because a loose count (reworded paragraphs whose words differ only by hyphens or spaces) also catches real
  spelling changes ("jointventure" to "joint venture", "adjunct federale" to "adjunct-federale", "ingeval" to "in
  geval"), the rule below needs the line end as evidence. Its effect, measured with the rule alone (no block
  divided at a heading): 35 Dutch and 13 French reworded paragraphs differ only by words broken at a line end and
  become unchanged; 18 and 11 more hold such a word beside another difference; 69 Dutch words in 7 comparisons and
  33 French words in 3.
- Headings: the sample asked for was read with counts. It is 56K1754 and the ten Dutch comparisons with the highest
  share of paragraphs not unchanged under diff-0.2, among the 206 of 350 that hold at least 20 paragraphs: 56K584,
  56K206, 56K1435, 56K1574 (all paragraphs), 56K1338, 56K1113, 56K931, 56K1715, 56K326, 56K736 (96 to 98%). In those
  ten, both languages together, 716 added paragraphs hold words the other version does not have, 233 removed ones
  are gone and 159 reworded ones differ in their words; 47 rows held only words that stand in order on the other
  side (20 added, 24 removed, 3 reworded): the same text divided into other paragraphs. So these ten are texts
  replaced or rewritten, and the comparison is right about them. In 56K1754 the cause asked about is real: the
  bill stores "HOOFDSTUK 1 / Algemene bepaling / Artikel 1 / ..." as one block and the adopted text stores each
  apart. Counted over the whole legislature as "stretches of adjoining rows that are not unchanged and hold the
  same words in order on both sides" (a lower bound): 314 Dutch rows in 86 stretches and 257 French rows in 78.

## Goals / Non-Goals

**Goals:**

- Set aside only what the stored lines prove, in the comparison alone, the same way for both versions and both
  languages, and say how often.
- Keep every byte of released material and every displayed wording as it is.

**Non-Goals:**

- Changing what is stored, what `flow` returns, the document page, or the search index.
- Recognising several paragraphs, a list or a quoted text stored as one block against several, or a paragraph cut
  by a page break before a capital letter or a digit. No evidence in the stored lines tells these from a real
  change; they stay and are described with their measured share (article 1 of the bill of 56K1754 is such a block:
  two paragraphs that the adopted text stores apart).
- A word broken twice (over three lines) and a word broken across a column or page inside a block boundary other
  than the continuation rule already joins.

## Decisions

**1. The comparison receives the stored lines beside the text.** `TextStage.printed(language)` returns
`(anchor, text, lines)` with `flow(lines) == text`; `paragraphs()` keeps returning pairs for every other caller. The
engine accepts pairs or triples: with a pair nothing new happens. Alternative considered: change `flow` so that a
soft hyphen at a line end joins. Rejected: it changes the displayed text, the search index and the frozen paragraphs
of every later release, and it would also join where the other version really prints two words.

**2. A line end breaks a word only with a letter and a hyphen before it and a lower-case letter after it.** The
hyphen is any of "-", U+00AD, U+2010, U+2011. A capital or a digit after the line end is not taken (a compound of
names, a number). The reconstruction is checked: the words rebuilt from the lines must equal the words of the text,
otherwise the paragraph is compared plainly.

**3. A break is read the other way only where that makes the place equal.** The plain comparison runs first. Only
breaks that stand in a difference are candidates, and only when the other paragraph holds the word the other reading
gives: for two halves, the joined word (or the same word across a line end of its own); for a joined "netwerk-en", a
word of the other version that ends in a hyphen with the same letters. After re-aligning, a reading is kept only if
all its words land in equal stretches. Consequence: no reading can create a new difference or hide one that is not
at a line end, and the rule is symmetrical because both sides are treated alike. Read the other way, "netwerk-" /
"en" is "netwerk-", a space and "en": the space is compared and has no text, so nothing shown changes. Without it
one real pair (56K1766, where "inlichtingen- en veiligheidsdiensten" comes back three times in the paragraph) was
read from the line end when the bill was named first and not when the adopted text was, because the aligner takes
the first of two equally long matches. "niet-" / "discriminerende",
"vice-" / "eersteminister", "e-mail" and "c'est-à-dire" already compare as before, because their hyphen stands
between letters; they are not candidates.

**4. Headings are cut before the existing joins.** `cut_headings` runs first, then the continuation join, then the
article-heading join, so a cut-off "Artikel 1" is joined to its paragraph exactly as a block of its own would be. An
article line is cut before only (its text follows); a division line (chapter, title, section, subsection, book, with
a number and optional "(nieuw)" or "(vroeger ...)" note) before and after. Guards: the line starts with a capital,
the previous line does not end in a comma or hyphen, the next line does not start in lower case. In the data of
legislature 56 these guards refused no line that was a heading. Every piece keeps the anchor of its block, so
citations still point at the stored block.

**5. Blocks trimmed by the version finder keep their lines.** A detected version leaves out the royal formula or
the closing line that a block runs into its first or last article. `lines_of(lines, part)` returns the lines of the
remaining part, and the part on one line when it cannot be placed exactly once, in which case nothing is read from
line ends for that block.

**6. Counted, not hidden.** `Row.line_ends` and `headings_cut()` feed the statement above the comparison, two new
columns of the stored counts, two coverage figures and two JSON keys of the working copy. The wording gives counts
of words and places, never a rate per dossier.

**7. Releases.** `FrozenStage.printed()` returns the frozen pairs, so the engine behaves for a release exactly as
diff-0.2 did; the release JSON is not touched. What changes on a release comparison page: the engine name in the
note and in the form's default links, and one added sentence. The existing rule stays: an address that names another
engine version answers "not found" with an explanation, so a copied link carrying `engine=diff-0.2` stops resolving,
as happened at the change from diff-0.1. The working comparison stops offering the release address when it read
anything from line ends, because the release page would then show more marks than the page the reader came from.

**8. Refresh.** `_Refresh.texts()` adds the main documents without text of a dossier that has no version documents
to the list it already walks, between the versions and the amendment sheets. Budget, archived-answer handling,
failure reporting, the "text stored" event and the search index all come from the existing `text()` and
`read_document` path. `owed_texts()` already selects by "listed by a refresh, never obtained, no text", so a main
document the limit did not reach is picked up by the next run without new code.

## Risks / Trade-offs

- [A real change from "netwerk- en" to "netwerk-en" at a line end is set aside] → Only when the line end is there in
  the stored block and the other version prints the hanging form; both printings are shown, and the count above the
  comparison tells the reader that something was set aside.
- [Cutting headings adds paragraphs, so some comparisons show more rows] → A heading that was renumbered now shows
  as its own changed or removed/added row instead of being hidden in a reworded block; measured and reported.
- [Counts of legislature 56 move] → Version bump of engine and counts; before and after totals are in the README.
- [Refresh backlog] → Dossiers earlier refresh runs wrote, without an adopted text and without main text, become
  owed. The runs after deployment spend part of their budget on them before new numbers. Running
  `import_texts <legislature> --scope main` once clears it in bulk; stated in DEPLOYMENT.md.
- [The hand check of 30 comparisons was drawn and read against diff-0.2] → The README says so.

## Migration Plan

1. `migrate` (two columns with default 0 on the stored counts).
2. `build_change_summary 55`, `build_change_summary 56`: no request, a few minutes. Until then the pages say the
   counts are being made again (existing behaviour for outdated counts).
3. Rollback: deploy the previous code; the columns can stay; run `build_change_summary` again.
