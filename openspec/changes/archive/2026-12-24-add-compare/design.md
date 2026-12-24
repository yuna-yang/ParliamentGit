## Decisions

1. **Stages are editorial data.** Software cannot know that page 3 of document 001, and not its cover page, is "the text". The editor names the first and last block; the stage's text in a language is every body block of that language in the run.
2. **Pointer stages need the document's own words.** `same_as` is accepted only if the named evidence block contains a resolved reference to the document and page of the target stage. Otherwise an editor could declare two versions equal without evidence.
3. **difflib.SequenceMatcher with `autojunk=False`** at both levels: paragraph keys first, then word tokens. Paragraphs in a changed stretch are paired in order when their similarity ratio is at least 0.5; this keeps a rewritten paragraph together instead of showing it as one deletion plus one insertion.
4. **Comparison keys vs. displayed text.** Tokens are compared by a key that drops hyphens and unifies quotation marks and spaces; the displayed text is always the original. The cost (hyphen-only or quote-style-only changes are invisible) is stated on the page.
5. **Server-rendered result, HTMX as enhancement.** The same view returns the whole page or, for an HTMX request, only the result fragment (`Vary: HX-Request`). The page works with scripts disabled. htmx is configured without injected styles and without eval so it runs under the site's content security policy.
6. **Accessible marking:** `<ins>`/`<del>` plus visually hidden "added:" / "removed:" text and a textual tag per changed paragraph, so the difference does not depend on colour or on a screen reader announcing the elements.

## Risks / Trade-offs

- Paragraph pairing is greedy and in order: a paragraph moved far away shows as removed and added.
- The 0.5 threshold was chosen on synthetic cases; the suite pins the expected marking for each kind of edit so a change of threshold or engine shows up as a failing test.
