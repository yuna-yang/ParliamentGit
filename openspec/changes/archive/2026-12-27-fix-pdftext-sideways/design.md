# Design

## How far a letter is turned

pdfplumber's `upright` comes from pdfminer: `0 < a*d and b*c <= 0` on the letter's matrix. A letter turned 180 degrees
(`a` and `d` negative) is "upright", and 90 and 270 degrees are both "not upright", read top to bottom. The split
therefore uses the matrix itself (`turn_of`): the angle of the baseline, `atan2(b, a)`, to the nearest quarter turn,
counted counter-clockwise. The matrix pdfplumber gives is the text matrix times the current transformation matrix,
so a table turned with `cm` (as landscape tables usually are) counts as much as one turned with `Tm`, and a page's
/Rotate counts as the letters are seen on the turned page.

- An italic font slants its letters through `c`; the baseline stays at 0 degrees.
- A letter with a negative determinant is mirrored: its "up" is not a quarter turn of its baseline's, so the frames
  below do not fit it. It stays with the upright letters, read as before. None was found in the probes (56K0651001,
  56K1243001: 0 mirrored letters); the diagnosis's "mirrored words" of 56K1243001 are reversed words of turned text.
- No letter off a quarter turn by more than 1 degree was found in the two documents counted (56K0651001,
  56K1243001). A letter at another angle goes to the nearest quarter (45 degrees exactly goes to 0, by Python's
  rounding).
- The diagnosis found every turned page of legislature 56 at 90 degrees. The probes found 180 degrees too: two labels
  of 56K1058001 (pp. 39 and 81) are printed upside down. pdfplumber counted them upright, so they were read from right
  to left; they now read "Sur proposition d'Elia".

## Reading frames

Each turned set is moved into the frame in which its letters stand upright and read from left to right, line under
line. In pdfplumber's coordinates (x to the right, top downwards, relative to the page box):

| turn | frame x0, x1 | frame top, bottom | frame height |
|---|---|---|---|
| 90 (reads upwards) | page height minus bottom, minus top | x0, x1 | page width |
| 180 | page width minus x1, minus x0 | page height minus bottom, minus top | page height |
| 270 (reads downwards) | top, bottom | page width minus x1, minus x0 | page width |

The letters are copied with these coordinates and `upright` set, and go through pdfplumber's `extract_words` with
the same tolerances, then `_page_blocks`: lines, bands, gutters, columns, paragraphs and the language of each column,
all unchanged.

**No header or footer in a turned frame.** The upright reading takes the lines in the top 7.5% and bottom 8% of the
page as running text. Applied in a turned frame, those margins are the sides of the sheet. A first probe did so, and
the lines it took as running split by side:

- at the frame's top (the page's left side), repeated titles of turned budget pages: "32 FOD ECONOMIE, KMO,
  MIDDENSTAND EN ENERGIE" 21 times in 56K0714007, "Inkomsten - Recettes" and "Uitgaven - Dépenses" 79 times in each of
  56K0714006 and 009;
- at the frame's bottom (the page's right side, x0 546 to 565), 36 table rows of 56K0530004 ("- Geraamde betalingen
  12.306 185 12.491", "407 8 415"): a landscape table runs to within about 30 pt of the page's side, and 8% of a 595 pt
  frame is 47.6 pt.

A row taken as running leaves every reader that reads body text (search, the version finder, the discussion and
amendment readers) and is compared by the cross-check on its letters only, so a misread line would not show. A rule
for one side only would be fitted to these documents. So every turned line is body: the header and footer of the
printed sheet are its upright ones. The cost, stated as a limit: the repeated titles of turned pages are stored as body
lines (they are still text of the page, and the check still tests them as lines).

The box of each block is turned back (`_unturned`, the inverse map) before it is rounded, so the stored place is where
the letters are on the page: the amendment reader compares `x0` and `x1` with the middle of the page, and an anchor
cites a place on the page.

## Order and bands

The upright set is read first, from the page's own chars in their order: a page without turned letters gives the same
words, so the same blocks, as pdftext-0.3. The turned sets follow in the order 90, 180, 270, each with its band numbers
continuing after the last band given on the page (the upright header and footer included). Store and anchors are
unchanged: anchors are numbered per page in this order.

## The mark is not stored

`BlockRec.rotation` carries the turn. `TextBlock` has no field for it, and adding one needs a migration and a change to
`legislation/handlers.store_text`, outside the files this item owns; nothing reads it yet. A rotated block is an
ordinary body (or running) block: a new `role` would take it out of every reader that filters `role="body"` (search,
the version finder, the discussion reader, the amendment reader) and out of the line test of the cross-check, which
would then agree because the lines vanished, not because they were read right.

## Independence

The rules use pdfplumber's data only (the letters' matrices and boxes). The second reading (PDFium,
`crosscheck/pdfwords.py`) is not changed and learns none of them; it gives turned text in the order of the file.
