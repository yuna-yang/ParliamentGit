## Why

Committee reports are marked "read in part" or "could not be read" although the text is there. On the local database
(501 report readings, reader `reports-0.2`) 61 were read in part and 5 refused. The owner asked on 27 December 2026:
"why only read in part, try to read full". The causes are general: headings of voting parts the reader does not know,
a vote grammar that misses whole forms of sentence (inside parts counted as read, too), and ordinary sentences of the
discussion counted as unread votes.

## What Changes

- Part headings are recognised from the components of the title in Dutch and French, not from a list of literal
  titles: the discussion of the articles (also "Bespreking en stemmingen", "Artikelgewijze ...", a dash instead of
  "en"), the votes (also a numeral without a dash), and parts that vote on something else (considerans, requests,
  an amendment, the article 82.1 meeting). The last kind gets no article-number basis.
- The vote grammar reads the forms the reports print: more objects (considerans, request, point, recommendation,
  "Art."), more adjectives, inverted word order, item labels before the subject, past tense with a printed count,
  words broken at a line end with a non-breaking hyphen, blocks of undetermined language.
- A sentence that only speaks of voting (a modal verb, a conditional, "Il est essentiel que ...", a quotation) is no
  vote sentence.
- A sentence outside the voting parts is kept as a vote sentence only when it prints a result of the vote or a
  withdrawal of numbered amendments; it is stored under the part it stands in. The note "votes outside" goes.
- A report of which votes and no article passage are read counts as "read".
- `REPORTS_VERSION` becomes `reports-0.3`: `read_discussion` reads the stored texts again, without a request.

## Capabilities

### Modified Capabilities

- `article-discussion`: which headings open the parts that are read, what counts as a printed vote, where a vote
  outside those parts goes, and what "read" means.

## Impact

`legislation/reports.py`, `legislation/passages.py` (dotted numbers, reports only), `legislation/discussion.py`, `legislation/bulkreports.py` (words of the log),
`reader/discussion.py` and its template. No migration, no new dependency, no request. `pdftext.py` and stored texts are
not touched.
