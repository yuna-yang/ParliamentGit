## Why

Work item 17 found versions of a bill's text by software on 177 stored texts. After the remaining texts of legislature 56 were downloaded (1,240 documents of 378 dossiers), the finder met printed forms it did not know, and an independent reading of the result (four reviewers, each finding checked by a second one, 28 reports, all reproduced) showed versions that were wrong in ways a reader cannot see: a French last article missing, an article cut after "Assentiment est", annexes inside an adopted text, one committee's articles of a programme law compared with the whole law.

## What Changes

- The King's closing line is recognised in the forms the Chamber prints: "Gegeven te Brussel, op ...", a town such as "L'Île-d'Yeu", a date on the 1st ("le 1er mars"), "Gedaan te / Fait à ...", place and date alone, place, date and the King's name run into the last article, and the second language's line up to six blocks after the first. An article that gives assent ("Assentiment est donné à l'Accord ... du 4 avril 2024") is no longer read as that line.
- The royal formula printed in two blocks, special laws ("voorstel/ontwerp van bijzondere wet"), an opening heading with a misprint in one language.
- Date and signatures run into the last article of a members' bill are cut.
- Annex headings in ordinary case ("Bijlage", "Annexe au ..."), "Gezien om gevoegd te worden", and a cooperation agreement printed after the adopted text.
- A document that holds only some articles of the bill ("(art. 65 tot 74)" on its cover) is not a version. Of the bills a committee split, only the first document is.
- A statement of identity is found on the cover, across a hyphenated word, over three blocks and in the forms "zijn dezelfde als" / "sont identiques"; when it names pages that hold only part of the other text, no pointer is stored.
- Names of adoptions are read from words spread over several cover blocks; "articles adopted" documents are named as such.
- A version whose Dutch and French differ by more than a fifth in paragraphs is refused.
- Finder version `stagefinder-0.2`.

## Capabilities

### Modified Capabilities

- `detected-versions`: the marks listed above; two new refusals (part of a bill, languages of unlike length).

## Impact

`legislation/stagefinder.py`, `legislation/models.py` (which blocks may hold a formula or closing line), `tests/test_stagefinder.py`, README, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT-PLAN.md`. No migration. Versions are rebuilt with `find_versions 56`, without requests.
