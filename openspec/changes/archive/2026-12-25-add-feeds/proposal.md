## Why

The scheduled refresh (work item 22) records every difference it finds on a dossier page, and `/changes/` lists them, but a reader has to come back and look. Work item 27 of `docs/DEVELOPMENT-PLAN.md` lets a reader follow a dossier, a topic or the whole site from a feed reader, without an account and without leaving an e-mail address (the owner decided: no e-mail alerts, no reader accounts). In the same item the owner answered a pending question: the licence of the site's own compilation of the data is CC BY 4.0.

## What Changes

- **Three Atom 1.0 feeds of recorded changes**, built with `django.contrib.syndication` from the stored `ChangeEvent` rows and nothing else: `/changes/feed/` (everything, newest first; `?kind=` narrows it to one kind of change, with the same check as the page), `/d/<code>/feed/` (one dossier) and `/topics/<descriptor>/feed/` (the dossiers that print that Eurovoc main descriptor, with the share of dossiers that print one computed and stated in the subtitle). No member feeds.
- **Entries a person can read without opening them**: the title names the dossier and what changed with the values as printed; the summary gives the value before and after, the dossier title as printed, when this site noticed the change (and that this is not when it happened at the Chamber), a link to the dossier on this site and the official address of the source. A version found by software says in the title and in the summary that no editor checked it. The id of an entry is built from the site address and the event's key and never changes; `updated` is the time the change was detected.
- **Feed level**: title, a subtitle that says what is and is not covered, self link, the rights statement with the licence, at most 100 entries, `Last-Modified`, `ETag`, `304 Not Modified` for a conditional request, and `Cache-Control: max-age`.
- **A configured site address.** New setting `SITE_URL`. Every absolute address in a feed comes from it and never from the `Host` header. Public mode (`DJANGO_HTTPS=1`) refuses to start without it; without it and with debug mode on, the address of the request is used; without it and with debug mode off, the feeds answer "not found" and the pages show no feed link.
- **Pages**: a "Follow" link and a `<link rel="alternate" type="application/atom+xml">` in the head of the dossier overview, the topic page and `/changes/`; a short text on `/changes/` that says what a feed is and that no account or e-mail address is needed. A row of the list of changes carries an anchor (`#event-<n>`), which the id of a feed entry names.
- **Licence**: `DATA_LICENCE_NAME` and `DATA_LICENCE_URL` default to CC BY 4.0 (`https://creativecommons.org/licenses/by/4.0/`) when neither is set; `.env.example`, the downloads page, `docs/API.md` and the tests follow; a new `LICENSE-DATA.md` says what the licence covers and what it does not.

Not in this change: member feeds, e-mail, reader accounts, a feed of corrections or releases, WebSub, feed paging (RFC 5005), a JSON Feed form, any request to an outside site, amendment sheets (work item 24). The citations of work item 20 keep building their address from the request; moving them to `SITE_URL` is left for a later item.

## Capabilities

### New Capabilities

- `change-feeds`: Atom feeds of the recorded changes for the site, a dossier and a topic, their caching, and the links that advertise them.

### Modified Capabilities

- `data-downloads`: the licence of the compilation is CC BY 4.0 unless the deployment names another or says none is chosen.
- `runtime-environment`: the site address is a validated setting, required in public mode.

## Impact

New `reader/feeds.py`, `reader/templates/reader/feed_entry.html`, `tests/test_feeds.py`, `LICENSE-DATA.md`. Changed: `reader/urls.py` (three routes), `reader/recent.py` (the check of `kind` shared with the feed; the feed address in the page context), `reader/topics.py` and `reader/views.py` (the feed address in the page context), templates `base.html` (one empty head block), `recent_changes.html`, `_recent_changes.html` (row anchor), `dossier.html`, `topic.html`; `releases/templates/releases/downloads.html`; `parliamentgit/settings.py`, `.env.example`, `.github/workflows/ci.yml` (the public-mode check names a site address); `tests/test_downloads.py`; `README.md`, `docs/API.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md` (row 27). No model or migration change, no new dependency, no request to any outside site.
