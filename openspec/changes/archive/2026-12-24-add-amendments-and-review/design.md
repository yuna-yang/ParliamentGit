## Decisions

1. **Read from text blocks, not from the PDF again.** The amendment parser works on the stored blocks, so every part keeps the anchor of its block.
2. **Roles by position:** heading (`N° n de …` / `Nr. n van …`), then a short target line (Art., Article unique, Enig artikel …), then instruction; from the first block that opens with a quotation mark onward it is proposed text; after `JUSTIFICATION` / `VERANTWOORDING` it is justification. A centred, single-column line of the form `Name (party)` is a signature. Anything that does not fit raises a review item instead of being forced into a role.
3. **Withdrawal is a printed marker,** stored as printed per language. It is displayed as "withdrawn, not voted on" and never as rejected. A marker the parser does not know, or one present in only one language, goes to review.
4. **Sponsor link is deliberately narrow:** exact family-name equality against the authors the dossier page lists for that very sheet (a closed list, usually one to ten people). Zero or several matches → no link and a review item. No matching against the whole chamber here.
5. **Review items are keyed** (dossier, kind, key) so that re-imports refresh rather than duplicate them. States: open, resolved, dismissed (both by an editor, note required), gone (set by the import when the issue no longer occurs).
6. **Django admin as the review desk** rather than custom screens: authentication, CSRF and audit of who changed what come with it.

## Risks / Trade-offs

- The role rules were written against one real sheet (55K3719/004) and synthetic variants; sheets with tables or sub-amendments will raise review items or mis-assign instruction/proposed text → the amendment page always links every part to its place in the document.
- Text extracted for a sheet stays stored if its PDF is later removed from the manifest.
