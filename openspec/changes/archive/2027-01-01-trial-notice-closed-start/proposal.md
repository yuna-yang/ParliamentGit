# A notice of a trial version, and a first start that opens nothing

## Why
The site may open as a trial version whose texts are known to contain errors; no page says so. And the deployment guide starts the application and the proxy before the data is there, so an empty site would be public while it loads. The guide also still says that the production stack was never started, although GitHub's checks start it on every change.

## What Changes
- `TRIAL_NOTICE=1` prints a notice above every page for readers; off by default. An unknown address gets a page of the site instead of the framework's bare text, so that it has the notice too.
- The guide starts the database only, loads and checks the data, and opens the site in the last step, after the owner's yes. A restore on a new server follows the same order.
- GitHub's checks run that closed start on the production stack.
- The guide says what has run and what has not.

## Impact
- Specs: dossier-reader, deployment-kit
- Code: `parliamentgit/settings.py`, `reader/trial.py`, `reader/templates/reader/base.html`, `reader/static/reader/site.css`, `.github/workflows/ci.yml`
- No migration, no rebuild of data.
