## Decisions

1. **A release stores the data, not a pointer to rows.** The payload is the complete export as JSON; the release page reads nothing else. Rows can be re-imported or deleted without touching what was published.
2. **One export function** feeds both the working-copy endpoint and the frozen payload, so the two cannot describe the dossier differently. The layout carries a format name (`parliamentgit-dossier-1`).
3. **Digest of canonical JSON** (sorted keys, compact separators, UTF-8) identifies a release and detects "nothing changed".
4. **Release numbers are site-wide**, assigned inside a transaction, so `/r/7/` is unambiguous. One release covers one dossier.
5. **The release holds facts and passages, not full document texts.** Text stages and amendment parts are included in full (they are what statements rest on); other pages of the PDFs are represented by the PDF digest and the digest of the XML. This keeps the release for the pilot case at a size that loads at once.
6. **Publishing is a command, not a web action.** The public site has no write path; the review desk stays the only place with a login.
7. **Open API access:** `Access-Control-Allow-Origin: *` on JSON responses, GET only (other methods get 405). No keys, no pagination yet: the lists are short while cases are curated by hand.
8. **Immutability** uses the same guard as source snapshots (model and queryset refuse update and delete). A database-level trigger, as for snapshots, is left out until PostgreSQL has been exercised.

## Risks / Trade-offs

- The frozen page uses today's template, so its look can change though its data cannot.
- Official PDFs linked from a release can move; the digests let a reader check a copy.
