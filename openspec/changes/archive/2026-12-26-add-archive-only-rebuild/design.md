# Design

## The switch reuses `allow_request`

`bulktexts.read_document` already takes `allow_request`. The scheduled refresh uses it. Where the site would have to
be asked, it returns `"no-budget"` and changes nothing. The import steps pass `allow_request=not archive_only`:

- `import_texts`, scope `adopted`: for every document;
- `import_texts`, scope `main`: `not archive_only and (not limit or requests < limit)`. With the switch a waiting
  document is not reported as "the limit was reached";
- `import_amendments` and `import_reports`: through `read_sheet_document` and `read_report_document`, which pass it on.
  A `"no-budget"` outcome is counted in a new `waiting` field before the counts of outcomes. It uses no limit and is not
  logged, as `import_votes` does with its waiting sittings.

A sheet or report whose stored text is current is read again from the stored text in every mode, with no request.

`--archive-only` with `--refetch-unreadable` is refused. Otherwise a damaged archived PDF would fall through to
`"no-budget"` and be counted as waiting, without saying why.

## One rule for "in the archive"

`read_document` reads the last answer kept for an address, and only when it starts with `%PDF-`. `plan_main` already
used that rule, through `_archived_pdf`. The planners of the sheets and the reports used any kept snapshot. That
differs from the run for a kept maintenance page, and then "waiting" would not equal "to ask of the site". The rule is
shared now:

- `archived_pdf(url)` serves the planners, one document at a time;
- `_where_from(documents, policy)` serves `plan_main` and the new `plan_adopted`. It looks the addresses up in parts
  of 500, because SQLite refuses very long expressions.

`plan_adopted` goes through the dossiers one at a time and in number order, as the run does. Its limit counts
dossiers, as the run's limit does. A first version prefetched all dossiers in one query, and on the work database
SQLite refused it ("Expression tree is too large").

## Evidence that nothing was requested

There is no request log apart from the run's JSONL log. The work-database runs are checked three ways:

- they run with the fetcher replaced by a function that counts its calls and refuses each one;
- the rows and the highest id of `SourceSnapshot` are compared before and after the run;
- the log lines with `"requested": true` are counted.

The tests replace the fetcher with one that fails the test when it is called.
