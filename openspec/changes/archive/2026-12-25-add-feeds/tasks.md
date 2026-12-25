## 1. Site address and licence settings

- [x] 1.1 Tests first (`tests/test_feeds.py`, `tests/test_downloads.py`): `SITE_URL` accepted and refused values, public mode without it refused; licence default CC BY 4.0, explicit empty name, URL without name; watch them fail
- [x] 1.2 `parliamentgit/settings.py`, `.env.example`, `.github/workflows/ci.yml` (site address for the public-mode check); the tests of 1.1 pass
- [x] 1.3 Downloads page text and its tests; `LICENSE-DATA.md`

## 2. Feeds

- [x] 2.1 Tests first: each feed parsed with the standard library XML parser (required feed and entry elements, order, limit of 100, ids unique and equal across two answers and across feeds), titles and summaries per kind, escaping, kind parameter, 400 and 404, topic coverage in the subtitle, empty dossier feed, rights, addresses from `SITE_URL` under another host name, no address and debug off; watch them fail
- [x] 2.2 `reader/feeds.py`, `reader/templates/reader/feed_entry.html`, routes in `reader/urls.py`, shared check of `kind` in `reader/recent.py`; the tests of 2.1 pass
- [x] 2.3 Tests first, then the code: `Last-Modified`, `ETag`, 304 for `If-None-Match` and `If-Modified-Since`, new `ETag` after a new event and after a corrected title, `Cache-Control`, HEAD, POST refused

## 3. Pages

- [x] 3.1 Tests first: Follow link and head link on `/changes/` (with kind, with dossier), the dossier overview and the topic page; help text; no link without a site address; row anchors
- [x] 3.2 Templates and page contexts; the tests of 3.1 pass

## 4. Checks and documents

- [x] 4.1 Full test suite, `openspec validate add-feeds`, `makemigrations --check --dry-run`
- [x] 4.2 Real run on the local database copy: events created inside a transaction that is rolled back; record what the three feeds contained, the bytes and the time of the site feed with 100 entries and of a 304
- [x] 4.3 `README.md` (status, layout, "Verified"), `docs/API.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md` row 27

## Workflow follow-up

- Archive the change so `openspec/specs/` is current; commit on `feature/feeds`. No push, no pull request, no merge.
