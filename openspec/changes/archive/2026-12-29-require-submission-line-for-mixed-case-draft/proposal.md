# A draft heading in lower case needs the submission line

## Why
The sections reader opens a preliminary-draft part on any block that is only "Voorontwerp van wet" / "Avant-projet de
loi" in any letter case. On a copy of the database (2026-12-29) this cuts the surrounding part in six government bills
where the words head no draft: a small-capitals sub-heading inside the Council of State opinion (56K0288001 p. 50,
56K0768001 p. 27, 56K1822001 p. 24), a field value of the impact-analysis form (56K1177001 p. 73, 56K1181001 p. 119)
and the subject line of an annexed note of an employers' federation (56K1780001 pp. 324, 374).

Every draft heading of a main document that is not in capitals and is genuine carries the line "onderworpen aan het
advies van de Raad van State" / "soumis à l'avis du Conseil d'État", in the same block or within the next three.

## What Changes
- A draft heading not printed in capitals opens a part only with that line. Headings in capitals are unchanged.
- Version sections-0.4; stored main documents are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/sections.py`. No model change, no migration, no new request.
- Existing databases need `manage.py read_discussion <legislature>` once.
