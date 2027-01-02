## Why
Faults found in the launch review of 2 January 2027. A page that failed on the server left no cause in any log. A few senders of very slow forms could hold every thread of the application. The guide let the first installation take the newest code instead of the code the data was made with, told the owner to restart a service to apply a changed setting (which does not apply it), and showed expected outputs that no longer match.

## What Changes
- The application writes the cause of a failing page to the error stream, without headers, addresses or form content.
- The proxy collects what a reader sends in full before the application hears of it, and refuses more than 1 MB.
- The guide checks out the chosen commit, records it, applies changed settings with the command that does so, and shows the present outputs.
- The backup keeps the program's list of stored files between nights.

## Impact
- Specs: runtime-environment, deployment-kit
- Code: `parliamentgit/settings.py`, `reader/readiness.py` (a hint), `docs/deploy/`, the container job of the checks on GitHub
