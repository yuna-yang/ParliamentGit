## Why

The check of the signatures cannot compare five sheets of legislature 56 although every name is printed and stored as text.
The amendment reader empties the signature lines of each amendment it does not read, also when the reason is one
quotation mark or a table. So 56K0125004, 56K0651002 and 56K0714007 show "no signature line was read", 56K0502004 lacks two
names, and on 56K1280045 Natalie Eggermont, printed under amendment 84, is named nowhere. That amendment, and 56K0956002
no. 1, are not read only because they open with "De volgende wijzigingen aanbrengen:" and no target line.

## What Changes

- The reader (`amendments-0.9`) keeps the names of an amendment that is not read when every reason concerns its wording
  alone and no line that was not read may be a name or begin another amendment. In every other case it has none, as before.
- The order that opens a list of changes, directly under the heading, needs no target line.
- The amendments page shows the names beside the reason.

## Capabilities

### Modified Capabilities
- `bulk-amendments`: what an amendment that is not read keeps, and an amendment without a target line.
- `amendments`: an amendment that opens with the order of a list of changes.

## Impact

`legislation/amendments.py`, the amendments page, docs. No migration. After deploying: `import_amendments 56`,
`match_names 56`, `cross_check 56 --check amendment-numbers --check sheet-signatories`.
