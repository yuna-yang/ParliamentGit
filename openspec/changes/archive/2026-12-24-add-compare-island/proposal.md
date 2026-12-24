## Why

Reading a comparison of a real bill (dozens of changed paragraphs) needs a few view controls: see only what changed, read one version cleanly, step from change to change. The plan reserves one small React component for this, as an enhancement that the page does not depend on. The project also needs written deployment notes that say what has and has not been run.

## What Changes

- A React component ("island") on the comparison page with three controls: only changed paragraphs; show both versions, the earlier or the later text; previous/next change with a spoken position ("Change 3 of 38").
- It acts on the server-rendered result by setting classes; it does not fetch or compute anything. After HTMX replaces the result it counts again. Without JavaScript the page is as before.
- Source in `frontend/` (React 19, bundled by esbuild); the built file is committed; CI rebuilds it, fails if the committed file differs, and runs the component's tests against the built file in a simulated page.
- `docs/DEPLOYMENT.md`: procedure, backups, and the list of what has never been run.

## Capabilities

### New Capabilities

- `compare-island`: the optional view controls of the comparison page.

### Modified Capabilities

None.

## Impact

`frontend/` (new), `reader/static/reader/island/`, comparison template and CSS, CI workflow, `.dockerignore`, `docs/DEPLOYMENT.md`, one Django test.
