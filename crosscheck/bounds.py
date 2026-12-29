"""Other ways to find where a version of a bill's text starts and ends in a document.

The first way is legislation.stagefinder: the headings ("WETSONTWERP", "HOOFDSTUK 1") and closing lines the Chamber
prints. The ways here are written without its functions and without its heading vocabulary, so that an error in one
is unlikely to be repeated by another:

* article run: the numbered articles themselves. In each language the article headings are read ("Artikel 1",
  "Art. 2", "Article 1er"), runs of consecutive numbers that start at 1 are formed, and the bill is the last run that
  is closed by a dating line ("Gegeven te Brussel, 18 mei 2026", "3 april 2026", "Brussel, 12 juni 2025");
* alignment: the words of another document of the same dossier that prints the text (for the main document: the
  adopted texts). The run of blocks that shares the most wording with that document is the text;
* bookmarks: the bookmarks the Chamber's own typesetting leaves in the PDF of a government bill, one per part
  ("56K1550001(W1550_MEM)", "..._AVP", "..._RVS", "..._PRJ", "..._COR"). The part marked PRJ or PJL is the bill; a
  bookmark names a page, so this way answers with pages, not paragraphs.

What they share, and so cannot check: the article run and the alignment read the same stored blocks as the first way
(a block cut wrongly by the PDF reader misleads all three: the text check in crosscheck.pdfwords looks at that); the
first way and the article run both end a government bill at the printed dating line.

Pure: lists in, positions out. A way that cannot answer raises NoAnswer with the reason; it never guesses.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

ARTICLE_RUN = "article-run-0.1"
ALIGNMENT = "alignment-0.1"
BOOKMARKS = "bookmarks-0.2"  # 0.2: the bookmarks of a second copy of the document are left out (PDF-8)


class NoAnswer(Exception):
    """This way cannot say where the text starts and ends; the message says why."""


@dataclass(frozen=True)
class Span:
    start: int  # index of the first block of the text, in the document's body blocks in reading order
    end: int  # index of the last


def one_line(text: str) -> str:
    """Block text on one line: a word hyphenated at a line end is joined, other lines get a space."""
    out = ""
    for line in text.split("\n"):
        line = line.strip()
        if line:
            out = line if not out else (out + line if out.endswith("-") else out + " " + line)
    return out


# ---------------------------------------------------------------- article run

# An article heading opens the block and is followed by the end of the block, a full stop, or the capital, digit or
# quotation mark that opens the article's first sentence. "Artikel 12 van dezelfde wet wordt opgeheven" is a sentence
# about another act; "Art. 2/1" and "Art. 2bis" are articles a bill inserts into another act, never its own numbering.
_HEADING = re.compile(r"^(?:[Aa]rt(?:ikel|icle)?\.?|ARTIKEL|ARTICLE|ART\.)\s*(\d{1,4}|premier)\s*(?:er|ER|ste)?"
                      r"(?=\s*\.|\s*$|\s+[^\Wa-zà-ÿ_]|\s+[“\"«(§])")
_ONLY_ARTICLE = re.compile(r"^(?:enig artikel|article unique)\b", re.IGNORECASE)
_MONTH = ("januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|"
          "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre")
_DATE = rf"\d{{1,2}}(?:er)?\s+(?:{_MONTH})\s+\d{{4}}"
# A dating line alone in its block: a date, or a place and a date ("Brussel, 12 juni 2025", "Donné à Bruxelles, le 18
# mai 2026"). "Deze wet treedt in werking op 1 januari 2026." has no comma before the date and is an article. The
# month is in lower case, as Dutch and French write it: "1 December 2023" in a table of an annex is no dating line.
_DATING_LINE = re.compile(rf"^(?:[^,.;:\d]{{2,40}},\s*(?:le\s+|op\s+|de\s+|den\s+)?)?{_DATE}\.?$")
# ... or run into the end of the last article, after the sentence that closes it: "... bekendgemaakt. Brussel, 24 oktober 2025. FILIP ..."
_DATING_INSIDE = re.compile(rf"[.;:”\"»]\s+(?:[A-ZÀ-Ý][^,.;:\d]{{1,40}},\s*(?:le\s+|op\s+|de\s+|den\s+)?){_DATE}")
TRAILING_WORDS = 3  # a last block of at most this many words without a closing mark is a page number or a name, not text


def article_number(text: str) -> int | None:
    """The number of the article whose heading opens this block (text on one line); None when none does."""
    if _ONLY_ARTICLE.match(text):
        return 1
    match = _HEADING.match(text)
    if match is None:
        return None
    return 1 if match.group(1) == "premier" else int(match.group(1))


@dataclass
class Run:
    first: int  # block that holds the heading of article 1
    last: int  # block that holds the heading of the last article of the run
    articles: int
    closed_at: int | None = None  # block of the dating line that closes the run; None: no dating line follows it
    closed_inside: bool = False  # the dating line is run into the block of the last article, which is then the last block


CLOSING_WITHIN = 60  # blocks; a dating line further than this after the last article heading closes something else


def article_runs(blocks, language: str) -> list[Run]:
    """The runs of consecutively numbered articles in one language, each from its article 1, in the order they open.
    A heading may stand on a line of its own inside a block. A heading extends the latest run that waits for its
    number; one whose number no run waits for is left out (an article quoted from another act). A dating line closes
    the run that was extended last, and a closed run takes no more articles."""
    runs: list[Run] = []
    current: Run | None = None  # the run extended last
    for i, block in enumerate(blocks):
        if block.language not in (language, "und"):
            continue
        for line in block.text.split("\n"):
            number = article_number(line.strip())
            if number == 1:
                current = Run(i, i, 1)
                runs.append(current)
            elif number is not None:
                waiting = next((r for r in reversed(runs) if r.closed_at is None and r.articles == number - 1), None)
                if waiting is not None:
                    waiting.last, waiting.articles, current = i, number, waiting
        if current is None or current.closed_at is not None or i - current.last > CLOSING_WITHIN:
            continue
        text = one_line(block.text)
        if i > current.last and _DATING_LINE.match(text):
            current.closed_at = i
        elif _DATING_INSIDE.search(text):
            current.closed_at, current.closed_inside = i, True
    return runs


def by_article_run(blocks, *, needs_closing: bool = True) -> Span:
    """The text is the last run of articles numbered from 1 that a dating line closes, in Dutch and in French; it
    starts at the first of the two headings of article 1 and ends before the dating line. needs_closing=False (a text
    adopted in committee prints no dating line): without any closed run, the last run ends with the document, so
    there this way cannot tell an annex from the text."""
    chosen, seen = [], 0
    for language in ("nl", "fr"):
        runs = article_runs(blocks, language)
        seen += len(runs)
        closed = [r for r in runs if r.closed_at is not None]
        if closed:
            chosen.append(closed[-1])
        elif runs and not needs_closing:
            chosen.append(runs[-1])
    if not chosen:
        raise NoAnswer("no line opens with the heading of an article 1" if not seen else "no run of articles numbered from 1 is closed by a dating line")
    if any(run.closed_at is not None for run in chosen):
        # A run that a dating line closes in one language says where the text ends; the other language's run, left
        # open because one of its headings was not read, would only say "the end of the document".
        chosen = [run for run in chosen if run.closed_at is not None]
    texts = {}

    def text(i):
        if i not in texts:
            texts[i] = one_line(blocks[i].text)
        return texts[i]

    ends = []
    for run in chosen:
        if run.closed_at is None:
            end = len(blocks) - 1
            while end > run.last and _stray(text(end)):
                end -= 1
        else:
            end = run.closed_at if run.closed_inside else run.closed_at - 1
        ends.append(end)
    if len(chosen) == 2 and (chosen[0].first > ends[1] or chosen[1].first > ends[0]):
        raise NoAnswer("the Dutch and the French run of articles found do not stand in the same part of the document")
    start, end = min(r.first for r in chosen), max(ends)
    last = max(r.last for r in chosen)
    while end > last and _DATING_LINE.match(text(end)):  # the first language's dating line, standing before the second's
        end -= 1
    return Span(start, end)


def _stray(text: str) -> bool:
    return len(text.split()) <= TRAILING_WORDS and not text.endswith((".", ";", ":", "”", "\"", "»"))


# ---------------------------------------------------------------- alignment with another document

SHINGLE = 4  # words; shorter blocks are compared whole
ALIKE = 0.5  # share of a block's shingles that the other document must hold
MIN_WORDS = 30  # a best run with fewer matching words than this is no alignment


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", one_line(text)).casefold())


FRONT_PAGES = 2  # the cover and the page of abbreviations behind it are the same in every document of the Chamber
BACK = 40  # blocks; the other document is read forwards, so matches this far back in it are the text printed once more
CONFIRM = 5  # ... when this many matching blocks in a row all lie that far back (one alone is a repeated phrase)
NEAR = 0.8  # a block of the other document holds a block when it holds this share of the best count of shared word runs


class Wording:
    """The wording of the document a text is aligned with: every run of SHINGLE words of each of its blocks with the
    blocks that hold it, and its short blocks whole."""

    def __init__(self, blocks):
        self.shingles: dict[tuple, list[int]] = {}
        self.short: set[tuple] = set()
        self.whole: set[tuple] = set()
        for position, block in enumerate(blocks):
            tokens = words(block.text)
            if len(tokens) < SHINGLE:
                self.short.add(tuple(tokens))
            else:
                self.whole.add(tuple(tokens))
            for i in range(len(tokens) - SHINGLE + 1):
                held = self.shingles.setdefault(tuple(tokens[i:i + SHINGLE]), [])
                if not held or held[-1] != position:
                    held.append(position)

    def score(self, text: str) -> tuple[int, list[int], bool]:
        """(+ the number of words of a block whose wording the other document holds, or - that number when it does
        not; the blocks of the other document that hold it best, empty for a short block or one not held; whether the
        other document holds the block word for word)."""
        tokens = words(text)
        if not tokens:
            return 0, [], False
        if len(tokens) < SHINGLE:
            return (len(tokens) if tuple(tokens) in self.short else -len(tokens)), [], False
        total = len(tokens) - SHINGLE + 1
        counts: dict[int, int] = {}
        shared = 0
        for i in range(total):
            held = self.shingles.get(tuple(tokens[i:i + SHINGLE]))
            if held:
                shared += 1
                for position in held:
                    counts[position] = counts.get(position, 0) + 1
        if shared < ALIKE * total:
            return -len(tokens), [], False
        most = max(counts.values())
        return len(tokens), sorted(p for p, n in counts.items() if n >= NEAR * most), tuple(tokens) in self.whole


def _printed_again(placed: list[list[int]]) -> set[int]:
    """Where the text starts once more: indexes into `placed` (the places in the other document of each block that has
    one, in reading order). The place reached is followed as the median of the next CONFIRM blocks, each taken at its
    place nearest to it, so one repeated phrase moves nothing; when that median falls BACK or more, the first block of
    those that lies that far back opens a new run."""
    from statistics import median

    starts: set[int] = set()
    reached = None
    n = 0
    while n < len(placed):
        window = placed[n:n + CONFIRM]
        if reached is None:
            reached = median(min(places) for places in window)
        else:
            nearest = [min(places, key=lambda p: abs(p - reached)) for places in window]
            now = median(nearest)
            if len(window) == CONFIRM and now < reached - BACK:
                n += next(k for k, place in enumerate(nearest) if place < reached - BACK)
                starts.add(n)
                reached = median(min(places) for places in placed[n:n + CONFIRM])
            else:
                reached = now
        n += 1
    return starts


def by_alignment(blocks, other_blocks, *, in_order: bool = False) -> Span:
    """The run of blocks that shares its wording with the other document. A run grows while the words of its blocks
    that the other document holds outnumber the words it does not hold, and ends where that balance was highest. Of
    the runs found, the text is the one with the most words in paragraphs the other document holds word for word: an
    explanatory memorandum quotes the bill inside its own sentences, the bill is the paragraphs themselves. Between
    runs that are equal in this, the later one.

    The cover and the page behind it are left out on both sides. in_order: the other document prints the text once
    (an adopted text); when the matches fall back to an earlier place in it and stay there, the text is being printed
    once more and a new run starts: a preliminary draft and the bill, one after the other, are two runs."""
    wording = Wording([b for b in other_blocks if b.page > FRONT_PAGES])
    if not wording.shingles:
        raise NoAnswer("the document to align with holds no text after its first two pages")
    scored = [(i, *wording.score(b.text)) for i, b in enumerate(blocks) if b.page > FRONT_PAGES]
    placed = [k for k, (_, _, places, _) in enumerate(scored) if places]
    again = {placed[n] for n in _printed_again([scored[k][2] for k in placed])} if in_order else set()
    best = None  # ((words held word for word, words held), span) of the best run so far
    total = top = same = held = opened = 0
    run = None  # the current run up to its highest balance: ((same, held), span)
    for k, (i, gain, _, whole) in enumerate(scored):
        if k in again or total <= 0:
            first = k
            if k in again:
                # The headings that stand before the first paragraph of the text printed again (too short to have a
                # place) belong to it, not to the end of the run before.
                while first > 0 and scored[first - 1][1] > 0 and not scored[first - 1][2]:
                    first -= 1
                if run is not None and first < k and run[1].end >= scored[first][0]:
                    taken = sum(g for at, g, _, _ in scored[first:k] if at <= run[1].end)
                    before = scored[first - 1][0] if first > 0 else -1
                    run = ((run[0][0], run[0][1] - taken), Span(run[1].start, before)) if before >= run[1].start else None
            if run is not None and (best is None or run[0] >= best[0]):
                best = run
            run, total, top, same, held, opened = None, 0, 0, 0, 0, i
            if k in again:
                total = held = sum(g for _, g, _, _ in scored[first:k])
                opened = scored[first][0]
        total += gain
        if gain > 0:
            held += gain
            same += gain if whole else 0
            if total >= top:
                top, run = total, ((same, held), Span(opened, i))
    if run is not None and (best is None or run[0] >= best[0]):
        best = run
    if best is None or best[0][1] < MIN_WORDS:
        raise NoAnswer("no part of the document shares enough wording with the other document")
    return best[1]


# ---------------------------------------------------------------- bookmarks of the PDF

_BILL_PARTS = {"PRJ", "PJL"}  # projet (de loi), as the Chamber's typesetting names the bill among the parts of the file


def bill_pages(bookmarks: list[tuple[str, int | None]], page_count: int) -> tuple[int, int]:
    """(first page, last page) of the part of a government bill's PDF that its bookmarks mark as the bill. bookmarks:
    (title, page index from 0) in the file's order. Annexes of the bill have a bookmark of their own ("..._PJL_ANNEXE")."""
    if not bookmarks:
        raise NoAnswer("the PDF has no bookmarks")
    parts = []
    for title, index in bookmarks:
        if index is None:
            continue
        names = {name for name in re.split(r"[^A-Za-z0-9]+", title.upper()) if name}
        parts.append((index, bool(names & _BILL_PARTS) and not any(name.startswith("ANN") for name in names)))
    bills = [index for index, is_bill in parts if is_bill]
    if not bills:
        raise NoAnswer("no bookmark of the PDF marks the bill (a part named PRJ or PJL)")
    if len(set(bills)) > 1:
        raise NoAnswer(f"{len(set(bills))} bookmarks of the PDF mark a bill; which one is this dossier's text is not said")
    first = bills[0]
    later = sorted(index for index, _ in parts if index > first)
    last = later[0] - 1 if later else page_count - 1
    return first + 1, last + 1


def first_copy(bookmarks: list[tuple[str, int | None]], page_count: int, second_copy_page: int | None) -> tuple[list[tuple[str, int | None]], int]:
    """(bookmarks, page count) of the first copy of a file that holds its document twice; of any other file, as given."""
    if second_copy_page is None:
        return bookmarks, page_count
    last = second_copy_page - 1
    return [(title, index) for title, index in bookmarks if index is None or index < last], last


def read_bookmarks(raw: bytes) -> tuple[list[tuple[str, int | None]], int]:
    """(bookmarks as (title, page index from 0), page count) of a PDF, read with PDFium (not with the reader the stored
    text was made with)."""
    import pypdfium2

    pdf = pypdfium2.PdfDocument(raw)
    try:
        marks = []
        for item in pdf.get_toc():
            dest = item.get_dest()
            marks.append((item.get_title(), dest.get_index() if dest is not None else None))
        return marks, len(pdf)
    finally:
        pdf.close()
