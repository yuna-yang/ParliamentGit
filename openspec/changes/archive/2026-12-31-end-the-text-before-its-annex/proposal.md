# End the text before its annex

## Why
25 documents of legislature 56 disagree on where the text ends or which text it is. In 22 an adopted text prints an annex
or tables behind the articles, which no line closes; one is a treaty with articles of its own, one a file with two bills,
one has tables. The stored version is right in all of them, and four treaties are compared with a bookmark only. The rows
that cannot be compared say "not found" for five different reasons.

## What Changes
- The annex behind an adopted text is found by comparing it with the main document: what that prints behind the bill's closing line and not in the bill is annex.
- A page behind the last article that opens with the heading of an annex opens one too, as where the main document is not stored.
- Of several closed runs of articles the one the King closes is the bill; a treaty is closed by its parties.
- A file with several numbered bills has no answer by articles or bookmarks.
- Reasons of their own: `ambiguous-pointer`, `partial-pointer`, `target-has-no-text`, `no-text-heading`, `rewritten-resolution`.

## Impact
`crosscheck/bounds.py` (`article-run-0.3`, `alignment-0.5`, `bookmarks-0.3`), `crosscheck/rules/bounds.py`
(`bounds-rules-0.4`), the text on the check's page. Every version-bounds row is made again once.
