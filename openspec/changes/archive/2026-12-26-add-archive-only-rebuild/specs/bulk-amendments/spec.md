# Spec Delta

## ADDED Requirements

### Requirement: A rebuild of the sheets from the archive only
With `--archive-only` the bulk amendment step SHALL make no request. A sheet whose stored text is current SHALL be
read again from that text, and a sheet whose last kept answer is a PDF SHALL be read from the archive. Any other sheet
SHALL be counted as waiting for a run that may ask the site and SHALL be left as it is. A waiting sheet SHALL NOT be
logged, SHALL NOT use up the limit and SHALL NOT be an error. The command SHALL print the number of waiting sheets.
The switch SHALL be refused together with `--refetch-unreadable`.

#### Scenario: New reader version
- **WHEN** the reader version changed and every sheet's text is stored
- **THEN** every sheet is read again from its stored text and no request is made

#### Scenario: Sheets never obtained
- **WHEN** two sheets have no copy in the archive and the command runs with `--archive-only`
- **THEN** no request is made, no reading is stored, and the command reports 2 waiting sheets

### Requirement: The plan counts a sheet as archived only when its last kept answer is a PDF
The dry run SHALL count a sheet as read from the archive only when the last answer kept for its address is a PDF,
which is how the run reads it. A sheet whose last kept answer is something else SHALL be counted among the requests.
With `--archive-only` the number of requests SHALL equal the number of sheets the run leaves waiting, and those sheets
SHALL NOT be counted against the limit.

#### Scenario: Maintenance page kept for a sheet
- **WHEN** the site answered a sheet's address with a maintenance page and that answer was kept
- **THEN** the dry run counts the sheet as a request, not as in the archive, and a run with `--archive-only` leaves it waiting
