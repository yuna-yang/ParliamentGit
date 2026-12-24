## Why

Working pages change whenever a case is re-imported or an editor corrects a link. A journalist or researcher needs something that can be cited and re-checked later, and a way to take the data out.

## What Changes

- A release: a numbered, frozen copy of everything stated about one dossier, with a digest and a note. Releases cannot be changed or deleted; a correction is a new release.
- `publish_release <case> --note "…"` publishes only when the case check passes, when something changed since the previous release, and when no review item is open (or the editor passes `--allow-open-review`, in which case the release lists the open points).
- Permanent page `/r/<number>/d/<dossier>/` rendered from the frozen copy alone; `/r/<number>/` redirects to it. The page says whether a newer release exists.
- Read-only JSON: `/api/v1/`, `/api/v1/dossiers/`, `/api/v1/dossiers/<code>/` (working copy, marked as such), `/api/v1/releases/`, `/api/v1/releases/<number>/` (immutable caching, ETag = digest).
- The dossier page lists its releases and links to the JSON.

## Capabilities

### New Capabilities

- `releases-api`: releases, their permanent pages and the read-only JSON interface.

### Modified Capabilities

None.

## Impact

New app `releases/` (model, migration, export, command, views, template), `reader/` (dossier page), settings and URL configuration, tests.
