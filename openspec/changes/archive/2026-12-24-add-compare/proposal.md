## Why

"How did the text change?" is the reader's first question. Answering it needs two things the sources do not give directly: which printed blocks are the bill's text at each stage, and a trustworthy word-level comparison of two such texts.

## What Changes

- Text stages declared by the editor in the manifest (`[[text_stage]]`): a run of blocks in a document, or a pointer to an earlier stage backed by the document's own sentence ("identical to DOC … p. 3"), which must be a resolved reference to the right document and page.
- A comparison engine: paragraph alignment, then word-by-word comparison, deterministic, standard library only. Extraction noise (line-end hyphens, quotation-mark style, non-breaking spaces) is not reported as change.
- Comparison page `/d/<dossier>/compare/` with version and language selectors, rendered on the server with `<ins>`/`<del>`, spoken markers for screen readers, a summary line, and links from every paragraph to its place in the documents. With JavaScript, HTMX swaps only the result and updates the address; without it the form reloads the page.
- When two versions are the same text by the document's own statement, the page says so and compares nothing.
- htmx 2.0.11 is vendored (0BSD licence) and served from the site.

## Capabilities

### New Capabilities

- `text-compare`: text stages, the comparison engine and the comparison page.

### Modified Capabilities

None.

## Impact

`legislation/` (`diffing.py`, TextStage model, migration, manifest hook), `reader/` (view, templates, tab, CSS, vendored script), manifest of 55K3719 (three stages), tests with a synthetic comparison suite.
