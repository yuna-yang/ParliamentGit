# One About page instead of a notice on every page

## Why
The owner wants the site to say that it is a trial version once, on an About page, and nowhere else.

## What Changes
- A page `/about/`, linked in the footer: the trial notice, what the site does, where its data comes from, corrections, the error report and the contact when one is set.
- The notice above every page and the setting `TRIAL_NOTICE` are removed. An unknown address keeps its page.
- The guide, the smoke test and GitHub's checks follow.

## Impact
- Specs: dossier-reader
- Code: `reader/templates/reader/about.html`, `base.html`, `reader/views.py`, `reader/urls.py`, `parliamentgit/settings.py`, `docs/deploy/smoke-test.sh`, `.github/workflows/ci.yml`
- No migration, no change of stored data, no change of a reader or check version.
