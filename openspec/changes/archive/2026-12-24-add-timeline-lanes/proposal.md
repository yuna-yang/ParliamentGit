## Why

The timeline was one list. A bill moves between places (committee, plenary, Senate), and a single list hides that movement. The layout idea comes from taiwanmemo-kit's timeline, which puts sub-topics in columns; no code was taken.

## What Changes

- The timeline is a table: one row per day, one column per place (dossier and documents, committee, plenary, Senate, other procedure). Only columns that hold something are shown.
- The place of a procedure-calendar line is read from the stage name the dossier page prints; a name that says none of the three goes to "other procedure".
- On narrow screens the table becomes a list and every entry carries its place as a label.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `timeline`: entries are placed in lanes.

## Impact

`reader/views.py`, timeline template, CSS, tests. No schema change.
