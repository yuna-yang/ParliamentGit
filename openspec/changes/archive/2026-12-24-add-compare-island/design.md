## Decisions

1. **The server stays the only source of the comparison.** The component never re-renders the text; it toggles `only-changed`, `view-earlier`, `view-later` on the result container and CSS does the rest. A wrong component can hide text but cannot show a wrong difference.
2. **Committed build, no Node in the image.** The site must run from the Python image alone. CI proves the committed file matches the source.
3. **esbuild, one IIFE file, no JSX runtime at run time,** `script-src 'self'` compatible: no inline script, no eval, no inline style.
4. **Tests run the built file** in jsdom, so what is tested is what is served.
5. **Accessibility:** native checkbox, radio buttons and buttons in a labelled group; position announced through a status region; the current change receives focus and a visible outline. In single-version views the hidden "added:/removed:" markers are removed together with the marking.
6. **Size:** the built file is about 219 kB (React DOM is most of it), loaded with `defer` on the comparison page only. Accepted for an optional enhancement on one page; a smaller library would not be the React the plan names.

## Risks / Trade-offs

- A committed build can go stale → the CI job compares it with a fresh build.
- esbuild output could differ between versions → the lock file pins it.
