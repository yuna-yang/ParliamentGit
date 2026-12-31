## Why

The check of where a bill's text starts and ends compares the first way with the wording another document of the dossier
also prints. That comparison ran past the end of the text: both documents print the same dating line, signatures, address
or annex tables, so they counted as shared text. It joined a bill with the preliminary draft before it, was misled by words
cut at a line end, and left out a text that starts on page 2 of a short document. Most rows of the check that disagreed did
so for one of these reasons, with the stored text right.

## What Changes

- A run of shared wording never crosses what the Chamber prints around a text: the address of a resolution, a type heading
  (WETSVOORSTEL, PROJET DE LOI), "Zie:", the dating line, the King's name, the signatures.
- Between those edges, the bill is the part with numbered articles in both languages of whose words the other document holds
  the largest share; a part the other document prints behind it (a treaty with articles of its own) is not the bill.
- A hyphen between two letters is left out when words are compared.
- Page 2 is left out only when it is the list of abbreviations.
- The rule that split a text printed twice in a row is dropped: the edges between the two do that.
- Method version alignment-0.2.

The tolerance of the check does not change.

## Capabilities

### Modified Capabilities
- `extraction-cross-check`: how the text that two documents share is delimited.

## Impact

`crosscheck/bounds.py`, `crosscheck/rules/bounds.py`, `crosscheck/about.py`; tests; README, development plan, deployment
notes. Every version-bounds row is computed again by `cross_check`. No migration, no request to any site.
