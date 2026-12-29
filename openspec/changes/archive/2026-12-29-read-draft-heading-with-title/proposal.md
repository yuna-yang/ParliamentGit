# Read the draft's heading printed in one block with its title

## Why
In five government bills of legislature 56 (56K1118001, 56K1715001, 56K1902001, 56K1915001, 56K1932001) the stored
text holds the heading of the preliminary draft, the line "onderworpen aan het advies van de Raad van State" /
"soumis à l'avis du Conseil d'État" and the title of the draft as one block. The sections reader accepts a heading
only when the whole block is the heading, so no preliminary draft is marked: the commentary on the articles runs on
into the draft, the draft's own "Artikel 1" is stored as a commentary passage in the bill's numbering and may be shown
beside the bill's article 1, and the passage of the last article takes in the draft's heading.

## What Changes
- A block whose first line is the draft's heading in capitals, followed at once by the line that says it was submitted
  to the Council of State, opens the preliminary draft, whatever stands under those lines. Only those lines are stored
  as the heading of the part.
- Without the submission line nothing changes: the title of a draft printed in an impact analysis or an annex opens no part.
- Version sections-0.3; stored main documents are read again from their stored blocks, without a request.

## Impact
- Capability: article-discussion. Code: `legislation/sections.py`, one line of `legislation/discussion.py`. No model
  change, no migration, no new request.
- Existing databases need `manage.py read_discussion <legislature>` once.
