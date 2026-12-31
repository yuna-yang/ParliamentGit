# Bound the versions by the ends the documents print

## Why
Five stored versions start or end at the wrong paragraph: an agreement or tables printed behind the text without a known heading, a closing line without its comma, the promulgation formula, a misprinted first heading. Fourteen documents that hold a part of a bill, a second bill split off, one of two bills or a very long text give no bounds at all, so nothing can check them.

## What Changes
- The heading of a cooperation agreement, alone or with its date, starts an annex; so do the paragraphs that document 001 prints behind the King's closing line, when they follow the bill's last paragraph.
- The closing line needs no comma when it has its block to itself; the promulgation formula stands outside the text; a misprinted heading beside the start belongs to it.
- Of two bills in one document the dossier's title tells which is meant.
- A document that holds some articles, or a second split-off bill, keeps its bounds in a table of its own (`TextPart`), named on the dossier page, never compared as a version.
- A text over the size limit is refused only when it is made of tables.

## Impact
- Specs: detected-versions
- Code: `legislation/stagefinder.py` (stagefinder-0.4), `legislation/models.py` and a migration, `legislation/handlers.py`, `crosscheck/rules/bounds.py`, the dossier page
