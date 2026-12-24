## Context

Single-developer pilot; no deployed database exists, so the initial migration is regenerated rather than patched.

## Goals / Non-Goals

**Goals:** no wrong record from a damaged or drifting page; "unchanged" works on live pages; evidence cannot be altered through the application; later source kinds plug in.
**Non-Goals:** PDF text, votes, review desk (next items); French page labels; running Docker locally (not installed).

## Decisions

1. **Two digests.** `sha256` is over the bytes exactly as received (the evidence). `content_sha256` is over the same bytes minus a trailing `<script id="f5_cspm">` block, which the Chamber's front end adds with a new token on every response (seen on a plenary report, 2026-12-24). Reuse is decided on `content_sha256`. Alternative rejected: storing normalised bytes only, which would make the archive differ from what the site served.
2. **Completeness marker.** Every dossier page seen ends with a "Chronologisch overzicht" link; a page without it is refused. Together with the Content-Length check this stops the truncated-page deletion. If the Chamber removes that link the importer stops loudly, which is the wanted behaviour.
3. **Parse everything, then write once.** Snapshots (evidence) are written as they are obtained and survive a failure; dossier records are written in one transaction after every source parsed.
4. **Handler registry** (`sources.importer.register`): one handler per source kind with `parse` (no database) and `apply` (inside the transaction). Chosen over one growing function because three more kinds follow.
5. **Immutability in three layers:** model `save/delete`, queryset `update/delete/bulk_update`, and a PostgreSQL trigger (the only layer that also covers raw SQL). SQLite test runs rely on the first two.
6. **Document identity = full printed code** (`55K3719004`, `55S0481001`), not the last three digits, so a Senate document can never collide with a Chamber one.
7. **Author entries without a profile link or separator are kept whole** in the name field with an empty party, rather than guessing where the name ends.
8. **Public mode is one switch** (`DJANGO_HTTPS=1`); it refuses debug mode and short or placeholder secrets. HSTS sub-domain and preload flags are left to the deployer.

## Risks / Trade-offs

- The noise pattern is specific to today's Chamber front end → a different injected block would again create a snapshot per fetch (harmless, visible as a growing snapshot count).
- The container, compose stack, CI and the PostgreSQL trigger have never been executed (no Docker, no PostgreSQL, no remote here) → first push must be watched.
- GitHub Action major versions are the ones that were known to work when written; the review suggested newer majors, not verified here.
