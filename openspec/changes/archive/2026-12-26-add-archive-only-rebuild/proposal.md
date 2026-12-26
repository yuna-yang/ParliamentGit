# Proposal

## Why

The cross-check fix plan rebuilds the stored texts and readings many times, after each change of the PDF extractor,
the amendment reader or the report reader. Every rebuild must be offline, from the snapshot archive only. Only
`import_votes` has a switch for that (`--archive-only`). `import_texts`, `import_amendments` and `import_reports` ask
the site for every document whose copy is not in the archive: `import_texts` with no limit would ask for every main
document that holds no text. A rebuild could therefore start requests by accident.

## What Changes

- `--archive-only` for `import_texts` (both scopes), `import_amendments` and `import_reports`, modelled on
  `import_votes`. With it no call reaches the fetcher. A document whose last kept answer is a PDF is read from the
  archive. Any other document is counted as **waiting** and left as it is. Waiting documents are not logged and are
  no error. The switch is refused together with `--refetch-unreadable`.
- `--dry-run` for `import_texts`, for both scopes. It prints the plan the run announces and asks and writes nothing.
  `plan_adopted` counts the scope `adopted` the way `plan_main` already counts the scope `main`.
- The dry runs of `import_amendments` and `import_reports` count an address as in the archive only when the last kept
  answer is a PDF, as the run reads it. Before, any kept answer counted, also a maintenance page that the run asks for
  again. With this change the dry run's number of requests is the number a run with `--archive-only` leaves waiting.

## Capabilities

### Modified Capabilities

- `bulk-document-text`: the archive-only switch and the dry run of `import_texts`.
- `bulk-amendments`: the archive-only switch, and the dry run's count of archived sheets.
- `article-discussion`: the archive-only switch of `import_reports`, and the dry run's count of archived reports.

## Impact

`legislation/bulktexts.py`, `legislation/bulkamendments.py` and `legislation/bulkreports.py`, the three commands, the
new `tests/test_archive_only.py`, `docs/DEPLOYMENT.md`, the README and the plan. The scheduled refresh and
`import_votes` are not changed. No migration and no version change: nothing stored is read differently.
