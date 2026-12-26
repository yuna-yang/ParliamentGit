# Spec Delta

## ADDED Requirements

### Requirement: A rebuild of the committee reports from the archive only
With `--archive-only` the command that brings in the committee reports SHALL make no request. A report whose stored
text is current SHALL be read again from that text, and a report whose last kept answer is a PDF SHALL be read from
the archive. Any other report SHALL be counted as waiting for a run that may ask the site and SHALL be left as it is.
A waiting report SHALL NOT be logged, SHALL NOT use up the limit and SHALL NOT be an error. The command SHALL print
the number of waiting reports. Its dry run SHALL count a report as in the archive only when the last kept answer for
its address is a PDF. With the switch the dry run's number of requests SHALL equal the number of reports the run
leaves waiting. The switch SHALL be refused together with `--refetch-unreadable`.

#### Scenario: Report never obtained
- **WHEN** one report has no copy in the archive and the command runs with `--archive-only`
- **THEN** no request is made, no reading is stored, and the command reports 1 waiting report

#### Scenario: New report reader
- **WHEN** the report reader's version changed and the report's text is stored
- **THEN** the report is read again from its stored text and no request is made
