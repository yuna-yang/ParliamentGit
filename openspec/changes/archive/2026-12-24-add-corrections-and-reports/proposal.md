## Why

A public site that states facts about votes and texts needs a way for readers to say "this is wrong" and a public record of what was corrected. The site has neither. The idea comes from taiwanmemo-kit (a corrections page and a report form); no code or text was taken from it.

## What Changes

- New app `corrections`: `ErrorReport` (private to editors) and `Correction` (public).
- `/report/`: a form any reader can use, reachable from a footer link on every page that carries the page's address. `/corrections/`: the public log, newest first.
- The form says who receives the report and how long it is kept; without a named contact (`SITE_CONTACT`) it is closed and collects nothing.
- `manage.py purge_reports`: carries out the periods the form states.
- The application's access log no longer records client addresses; the form's cookie ends with the browser session.

## Capabilities

### New Capabilities

- `corrections`: readers' reports, the corrections log, and what is kept about a report.

### Modified Capabilities

None.

## Impact

`corrections/` (new, one migration), settings (four values), base template footer, CSS, Dockerfile log format, `.env.example`, `docs/DEPLOYMENT.md`, tests.
