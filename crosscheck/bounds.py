"""Other ways to find where a version of a bill's text starts and ends in a document.

The first way is legislation.stagefinder: the headings ("WETSONTWERP", "HOOFDSTUK 1") and closing lines the Chamber
prints. The ways here are written without its functions and without its heading vocabulary, so that an error in one
is unlikely to be repeated by another:

* article run: the numbered articles themselves. In each language the article headings are read ("Artikel 1",
  "Art. 2", "Article 1er"), runs of consecutive numbers that start at 1 are formed, and the bill is the last run that
  is closed by a dating line ("Gegeven te Brussel, 18 mei 2026", "3 april 2026", "Brussel, 12 juni 2025"), the King's before
  any other, and that stands in no annex;
* alignment: the words of another document of the same dossier that prints the text (for the main document: the
  adopted texts). The run of blocks that shares the most wording with that document is the text. A run never crosses
  what the Chamber prints around a text (address, type heading, dating line, signatures), and of the parts of a file
  that hold numbered articles the bill is the one of whose words the other document holds the largest share;
* bookmarks: the bookmarks the Chamber's own typesetting leaves in the PDF of a government bill, one per part
  ("56K1550001(W1550_MEM)", "..._AVP", "..._RVS", "..._PRJ", "..._COR"). The part marked PRJ or PJL is the bill; a
  bookmark names a page, so this way answers with pages, not paragraphs.

What they share, and so cannot check: the article run and the alignment read the same stored blocks as the first way
(a block cut wrongly by the PDF reader misleads all three: the text check in crosscheck.pdfwords looks at that); all
three stop at the printed dating line, each by patterns of its own (the article run and the alignment share the names of
the months and the reading of the heading "Artikel 1"). The alignment does not end at that line because it stands there,
but it cannot run past it: that the text ends there is said by the shared words before it. An adopted text prints no such line: the article run and
the alignment stop before the annex behind it, both by annex_start (its heading, the wording of the main document, or
the share of figures in what follows).

Pure: lists in, positions out. A way that cannot answer raises NoAnswer with the reason; it never guesses.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from statistics import median

ARTICLE_RUN = "article-run-0.6"  # 0.6: "Eerste aanpassing" is no division, an annex behind the first closed run is not the text, tables need a second mark; 0.5: where the text ends in each language; a jump in the numbering is named; 0.4: a line that opens in lower case is no heading of a first division; a second proposal behind a signed one is not read; tables behind an adopted text by their figures
REQUEST_RUN = "request-run-0.2"
ALIGNMENT = "alignment-0.8"  # 0.8: the annex, as in article-run-0.6; 0.7: a date before the last paragraph of the other language is no edge, one with a misprinted year is; 0.6: the tables behind an adopted text are told by their figures
BOOKMARKS = "bookmarks-0.3"  # 0.2: the bookmarks of a second copy of the document are left out (PDF-8); 0.3: no answer for a file with several numbered bills


class NoAnswer(Exception):
    """This way cannot say where the text starts and ends; the message says why."""


class NumberingJump(NoAnswer):
    """The printed numbers of the articles skip one: an error of the document, not of the reading."""


class NoArticles(NoAnswer):
    """No line of the document opens with the heading of an article, of whatever number."""


class NotShared(NoAnswer):
    """No part of the document shares its wording with the other document."""


@dataclass(frozen=True)
class Span:
    start: int  # index of the first block of the text, in the document's body blocks in reading order
    end: int  # index of the last
    # Where the text ends in each language a closing line was read in: (language, index of its last block). Two columns
    # stored one behind the other end apart, with the first one's dating line between (56K0272001).
    ends: tuple = field(default=(), compare=False)


@dataclass(frozen=True)
class Shared:
    """What the wording shared with another document says. Where the text was amended at an edge, shared words cannot
    say which paragraph is the first or the last: then the answer there is a range, and only the span's own paragraph
    is a point the words give."""
    span: Span  # the run of shared wording
    first: tuple[int, int]  # the text starts at one of these blocks: (earliest, latest)
    last: tuple[int, int]  # ... and ends at one of these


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
_HEADING = re.compile(r"^(?:[Aa]rt(?:ikel|icle)?\.?|ARTIKEL|ARTICLE|ART\.)\s*(\d{1,4}(?!\.?\d)|premier)\s*(?:er|ER|ste)?"
                      r"(?=\s*\.|\s*$|\s+[^\Wa-zà-ÿ_]|\s+[“\"«(§])")
_ONLY_ARTICLE = re.compile(r"^(?:enig artikel|article unique)\b", re.IGNORECASE)
_MONTH = ("januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|"
          "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre")
# The King's line needs no comma: "Gegeven te Brussel 18 januari 2026," (56K1314001). "Gedaan te", "Fait à" close a treaty.
_GIVEN_AT = r"(?i:gegeven|donné)\s+(?:te|à)\s+"
_GIVEN = re.compile(rf"^{_GIVEN_AT}")
_DATE = rf"\d{{1,2}}(?:er)?\s+(?:{_MONTH})\s+\d{{4}}"
# A dating line alone in its block: a date, or a place and a date ("Brussel, 12 juni 2025", "Donné à Bruxelles, le 18
# mai 2026"). "Deze wet treedt in werking op 1 januari 2026." has no comma before the date and is an article. The
# month is in lower case, as Dutch and French write it: "1 December 2023" in a table of an annex is no dating line.
_PRINTED = rf"\d{{1,2}}(?:er)?\s+(?:{_MONTH})\s+\d{{3,5}}"  # a line that holds only this is a dating line, also when a digit of the year is misprinted: "Gegeven te Brussel, 22 juni 206." (56K1620001)
_DATING_LINE = re.compile(rf"^(?:(?:[^,.;:\d]{{2,40}},\s*(?:le\s+|op\s+|de\s+|den\s+)?)?{_PRINTED}\s*\.?|{_GIVEN_AT}[^.;:\d]{{2,30}}?,?\s*(?:le\s+|op\s+)?{_PRINTED}\s*[.,]?)$")
# ... or run into the end of the last article, after the sentence that closes it: "... bekendgemaakt. Brussel, 24 oktober 2025. FILIP ..."
_CLOSES = ".;:”\"» \n"
_DATING_INSIDE = re.compile(rf"[.;:”\"»]\s+(?:[A-ZÀ-Ý][^,.;:\d]{{1,40}},\s*(?:le\s+|op\s+|de\s+|den\s+)?){_DATE}")
# What the King's order to publish the law begins with. It is printed under a bill the government signs and is no part of it.
_PROMULGATION = re.compile(r"^(?:kondigen deze wet af|promulguons la présente loi)\b", re.IGNORECASE)
TRAILING_WORDS = 3  # a last block of at most this many words without a closing mark is a page number or a name, not text


# "Art. 1.12", the twelfth article of book 1: a code numbers its articles so, and "Art. 1.1" is not article 1 of a bill.
_DECIMAL = re.compile(r"^(?:[Aa]rt(?:ikel|icle)?\.?|ARTIKEL|ARTICLE|ART\.)\s*(\d{1,2})\.(\d{1,4})(?=\s*\.?\s*$|\.?\s+(?:[^\Wa-zà-ÿ_]|[“\"«(§]))")


def book_article(text: str) -> tuple[int, int] | None:
    """(book, article) of a heading with a decimal number."""
    match = _DECIMAL.match(text)
    return (int(match.group(1)), int(match.group(2))) if match else None


def article_number(text: str) -> int | None:
    """The number of the article whose heading opens this block (text on one line); None when none does, or when the
    number is a decimal one."""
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
    at: tuple[int, int]  # (book, number) of that article; book 0 where the articles are numbered through
    closed_at: int | None = None  # block of the dating line that closes the run; None: no dating line follows it
    by_king: bool = False  # the dating line is the King's ("Gegeven te", "Donné à"), not that of the parties to a treaty or of members
    closed_inside: bool = False  # the dating line is run into the block of the last article, which is then the last block


CLOSING_WITHIN = 60  # blocks; a dating line further than this after the last article heading closes something else


def opens_articles(text: str) -> bool:
    """Whether this line is the heading of a first article: "Artikel 1", or "Art. 1.1" of a code."""
    return article_number(text) == 1 or book_article(text) == (1, 1)


def article_runs(blocks, language: str) -> list[Run]:
    """The runs of consecutively numbered articles in one language, each from its article 1, in the order they open.
    Decimal numbers are followed only where no run from a plain article 1 is closed: a bill that puts articles 1.1 and
    on into a code has articles of its own, and a memorandum may comment on "Artikel 1" of a code."""
    plain = _article_runs(blocks, language, lambda line: (0, number) if (number := article_number(line)) is not None else None)
    if any(run.closed_at is not None for run in plain):
        return plain
    decimal = _article_runs(blocks, language, book_article)
    return decimal if not plain or any(run.closed_at is not None for run in decimal) else plain


def _article_runs(blocks, language: str, numbered) -> list[Run]:
    """The runs of articles whose headings numbered() reads as (book, number); after the last article of a book comes the first of the next.
    A heading may stand on a line of its own inside a block. A heading extends the latest run that waits for its
    number; one whose number no run waits for is left out (an article quoted from another act). A dating line closes
    the run that was extended last, and a closed run takes no more articles."""
    runs: list[Run] = []
    current: Run | None = None  # the run extended last
    for i, block in enumerate(blocks):
        if block.language not in (language, "und"):
            continue
        for line in block.text.split("\n"):
            at = numbered(line.strip())
            if at in ((0, 1), (1, 1)):
                current = Run(i, i, at)
                runs.append(current)
            elif at is not None:
                before = [(at[0], at[1] - 1)] if at[1] > 1 else []  # the article before this one ...
                waiting = next((r for r in reversed(runs) if r.closed_at is None and (r.at in before or at[1] == 1 and r.at[0] == at[0] - 1)), None)
                if waiting is not None:
                    waiting.last, waiting.at, current = i, at, waiting
        if current is None or current.closed_at is not None or i - current.last > CLOSING_WITHIN:
            continue
        text = one_line(block.text)
        if i > current.last and _DATING_LINE.match(text):
            current.closed_at, current.by_king = i, _GIVEN.match(text) is not None
        elif inside := _DATING_INSIDE.search(text):
            current.closed_at, current.closed_inside = i, True
            current.by_king = _GIVEN.match(inside.group().lstrip(_CLOSES)) is not None
    return runs


def by_article_run(blocks, *, needs_closing: bool = True) -> Span:
    """The text is the last run of articles numbered from 1, outside an annex, that the King's dating line closes, or
    where he closes none the last that any dating line closes, in Dutch and in French; it starts at the headings of the
    first division above article 1 and ends before the dating line. needs_closing=False (a text adopted in committee
    prints no dating line): without any closed run, the last run ends with the document. So the caller first takes off
    an annex behind such a text (annex_start)."""
    if len(bills := numbered_bills(blocks)) > 1:
        raise NoAnswer(f"the file holds {len(bills)} numbered bills, and the articles do not say which one is this dossier's")
    chosen, by_language, seen = [], [], 0
    for language in ("nl", "fr"):
        runs = article_runs(blocks, language)
        seen += len(runs)
        closed = [r for r in runs if r.closed_at is not None]
        # An annex has articles of its own, and may be a decree the King closed. He closes the bill; the parties close the treaty behind it.
        closed = [r for r in closed if not _in_annex(blocks, r)] or closed
        closed = [r for r in closed if r.by_king] or _before_second_proposal(blocks, closed)
        if closed:
            chosen.append(closed[-1])
            by_language.append((language, closed[-1]))
        elif runs and not needs_closing:
            chosen.append(runs[-1])
    if not chosen:
        if not seen:
            numbered = any(_HEADING.match(line.strip()) or _DECIMAL.match(line.strip()) for block in blocks for line in block.text.split("\n"))
            raise (NoAnswer if numbered else NoArticles)("no line opens with the heading of an article 1")
        if jump := _jump(blocks):
            raise NumberingJump(f"the printed numbering jumps from article {jump[0]} to article {jump[1]}, so no run of articles reaches the dating line")
        raise NoAnswer("no run of articles numbered from 1 is closed by a dating line")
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

    def last_of(run: Run, language: str) -> int:
        """The last block of the run in its own language: before its dating line, whatever the other language prints there."""
        return next((i for i in range(run.closed_at - (not run.closed_inside), run.last, -1)
                     if blocks[i].language == language and not _DATING_LINE.match(text(i)) and not _PROMULGATION.match(text(i))), run.last)

    last = max(r.last for r in chosen)
    while end > last and (_DATING_LINE.match(text(end)) or _PROMULGATION.match(text(end))):  # the first language's dating line stands before the second's
        end -= 1
    return Span(_first_division(blocks, start), end, tuple((language, last_of(run, language)) for language, run in by_language))


def _jump(blocks) -> tuple[int, int] | None:
    """(7, 10) when the last run of articles stops at article 7 and the numbering goes on at 10, 11, and no heading of an
    article 8 is printed behind it in any language: a heading read in the wrong language is no fault of the document."""
    for language in ("nl", "fr"):
        runs = article_runs(blocks, language)
        if not runs or runs[-1].at[0]:
            continue
        behind = [number for block in blocks[runs[-1].last + 1:] for line in block.text.split("\n") if (number := article_number(line.strip())) is not None]
        after = runs[-1].at[1]
        if behind and after + 1 not in behind and behind[0] > after + 1 and behind[0] + 1 in behind:
            return after, behind[0]
    return None


SHORT = 25  # words; a heading, a title or the first line of an article, not a paragraph of a memorandum
# "HOOFDSTUK 1", "CHAPITRE IER", "TITEL I", "EERSTE BOEK", "CHAPITRE UN": a first division says its number with its first word or
# right behind it. "Wetsontwerp betreffende de rechtbanken van eerste aanleg" is a title, "Loi du 1er mai" holds a date.
# A heading opens with a capital or a number: "houdende eerste aanpassing van de Middelenbegroting" is the title of a budget.
# "Eerste aanpassing van de Middelenbegroting" is one too: a number in front of a word counts only for the word of a division.
_FIRST = re.compile(rf"^(?![a-zà-ÿ])(?!(?i:eerste|premi(?:er|ère)|1er|1re|1ère|1ste)\s+(?!(?i:deel|boek|titel|hoofdstuk|afdeling|onderafdeling|partie|livre|titre|chapitre|section|sous-section)\b))(?:[^\W\d][\w-]*\s+)?(?:(?:1|I|(?i:1er|1re|1ère|1ste|Ier|eerste|premi(?:er|ère)))(?!\w|[.,/-]\w|\s+(?i:{_MONTH})\b)|(?i:een|une?)$)")
_LONGEST_TITLE = 60  # words; a longer block, or one over SHORT that ends as a sentence does, is no title


def _first_division(blocks, article: int) -> int:
    """The first block of the headings that stand right above article 1 ("BOEK 1", its title, "HOOFDSTUK 1", its title,
    each in two languages): the farthest short block that numbers a first division, before a paragraph or an edge."""
    around, start = edges(blocks), article
    for i in range(article - 1, -1, -1):
        text = one_line(blocks[i].text)
        size = len(words(text))
        if i in around or size > _LONGEST_TITLE or size > SHORT and text.endswith((".", ";", ":", ",")):
            break
        if size <= SHORT and _FIRST.match(text):
            start = i
    return start


_ANNEX = re.compile(r"^(?:bijlagen?|annexes?)\b", re.IGNORECASE)


def _annex_heading(text: str) -> bool:
    """"BIJLAGE", "Bijlage 1 bij boek VII van het Wetboek"; not "Bijlage 1 bij dezelfde wet wordt vervangen als volgt:"."""
    text = one_line(text)
    size = len(words(text))
    return _ANNEX.match(text) is not None and size <= SHORT and not text.endswith((":", ";", ",")) and (size <= 3 or not text.endswith("."))


def _in_annex(blocks, run: Run) -> bool:
    """Whether the first heading of a part above the articles is that of an annex, and not the type heading of a text."""
    for i in range(run.first - 1, -1, -1):
        text = one_line(blocks[i].text)
        said = words(text)
        if _annex_heading(text):
            return True
        if said and said[0] in _KINDS and _KIND_WORDS.issuperset(said):
            return False
    return False


TITLE_WITHIN = 12  # blocks from the type heading of a text to its article 1: titles of a division stand between
SIGNED_WITHIN = 3  # blocks from the dating line to the names: the other language's date may stand between
_EXPLANATORY = re.compile(r"^(?:toelichting|développements)$", re.IGNORECASE)


def _before_second_proposal(blocks, closed: list[Run]) -> list[Run]:
    """An explanatory text introduces the proposal behind it. One that opens behind a run the members closed introduces
    another proposal: a new regulation, behind the proposal that annexes it to the Rules (56K1634001). So does the heading
    of an annex, or of another text, that opens a page behind a run that has its own type heading above it and names under its date; a memorandum
    that quotes an act with its date has neither (56K0272001)."""
    if not closed:
        return closed
    def says_its_kind(i: int) -> bool:
        said = words(one_line(blocks[i].text))
        return blocks[i].page not in front and bool(said) and said[0] in _KINDS and _KIND_WORDS.issuperset(said)

    front = _front(blocks)
    signed = next((run.closed_at for run in closed if any(map(says_its_kind, range(max(0, run.first - TITLE_WITHIN), run.first))) and any(_NAMES.match(text) or _SEVERAL_NAMES.match(text) for text in (
        one_line(block.text) for block in blocks[run.closed_at + 1:run.closed_at + 1 + SIGNED_WITHIN]))), len(blocks))

    def opens_another(i: int) -> bool:
        text = one_line(blocks[i].text)
        return _EXPLANATORY.match(text) is not None or i > signed and _opens_page(blocks, i) and (_annex_heading(text) or says_its_kind(i))

    again = next((i for i in range(closed[0].closed_at, len(blocks)) if opens_another(i)), len(blocks))
    return [run for run in closed if run.first < again]


# ---------------------------------------------------------------- run of recitals and requests

_RECITAL = re.compile(r"^([A-Z]{1,3})\s*\.\s*(?=\w)")
_REQUEST = re.compile(r"^(\d{1,3})((?:\.\d{1,2})*)\s*\.?\s+(?=\D)")
_SECTION = re.compile(r"^[IVX]+\s*[.)]?\s*[—–-]\s*\w")  # "II. — ALGEMENE BESPREKING", in capitals or not
_SECTION_INSIDE = re.compile(r"\s[IVX]+\s*\.\s*[—–-]\s*[A-ZÀ-Ý]")  # the same, run on from the paragraph above it
_LIST_ITEM = re.compile(r"^(?:[—–•-]|[a-zà-ÿ])")
SECTION_WITHIN = 24  # blocks from the last request to the section behind it: its paragraphs and its list, in two languages


def _next_letter(letters: str) -> str:
    """A, B, ... Z, AA, BB, ... ZZ, AAA: how the Chamber numbers recitals."""
    return "A" * (len(letters) + 1) if letters[0] == "Z" else chr(ord(letters[0]) + 1) * len(letters)


def _is_section(text: str) -> bool:
    return bool(_SECTION.match(text)) and not text.endswith((";", ":", ".", ","))


def _list_goes_on(blocks, i: int, language: str) -> bool:
    """Whether a request behind block i, before the next section, still ends as one in the middle of a list does: then the full
    stop above ("..., etc.") did not close the list. Block i itself is the one in question and does not vouch for itself."""
    for block in blocks[i + 1:]:
        text = one_line(block.text)
        if _is_section(text):
            return False
        if block.language in (language, "und") and _REQUEST.match(text) and text.endswith(";"):
            return True
    return False


def by_requests(blocks) -> Span:
    """The text of a resolution printed inside a report: the first run of recitals A, B, C ... with the requests 1, 2, 3 ...
    behind it, in Dutch and in French. It starts at recital A and ends with the last request and its list, which must stand
    close before a numbered section of the report; what is printed between the two is not taken for text."""
    runs = []
    for language in ("nl", "fr"):
        first = letters = last = closed = None
        number = 0
        listed, above = False, ""  # whether a block of the requests ended as one of a list does; how the last block of this language ends
        for i, block in enumerate(blocks):
            if block.page == 1:
                continue
            text = one_line(block.text)
            # The section's heading closes both languages: one of the two may not have been read.
            if first is not None and number and _is_section(text):
                closed = i
                break
            if block.language not in (language, "und"):
                continue
            recital, request = _RECITAL.match(text), _REQUEST.match(text)
            if recital and recital.group(1) == ("A" if letters is None else _next_letter(letters)):
                letters, number, listed = recital.group(1), 0, False  # the points of a recital may be numbered too
                first = i if first is None else first
            elif request and letters is not None:
                if int(request.group(1)) == number + 1 and not request.group(2):
                    if not (listed and above == ".") or _list_goes_on(blocks, i, language):  # a full stop closes a list of requests
                        number, last = number + 1, i
                elif int(request.group(1)) == number and request.group(2):
                    last = i
            listed = listed or number > 0 and text.endswith(";")
            if last == i or not request and not _stray(text):  # a page number or a note says nothing about how the block above it ends
                above = text.rstrip("”\"»’')] ")[-1:] or above
        if first is None or closed is None or closed - last > SECTION_WITHIN or len(letters) == 1 and letters < "C":
            continue
        if any(_SECTION_INSIDE.search(one_line(block.text)) for block in blocks[first:closed]):
            raise NoAnswer("the heading of a section of the report runs on from a paragraph of the text")
        again = next((int(m.group(1)) for block in blocks[closed:] if block.language in (language, "und") and (m := _REQUEST.match(one_line(block.text)))), None)
        if again == number + 1:
            raise NoAnswer(f"the requests go on with {again} behind the heading of a section")
        runs.append((first, last, closed))
    if not runs:
        raise NoAnswer("no run of recitals A, B, C and requests 1, 2, 3 stands before a numbered section of the report")
    end, closed = max(last for _, last, _ in runs), min(closed for _, _, closed in runs)
    # The list under the last request, or the rest of it on the next page: not behind the full stop that closes it in that language.
    while end + 1 < closed and _LIST_ITEM.match(one_line(blocks[end + 1].text)):
        above = next((b for b in reversed(blocks[:end + 1]) if b.language == blocks[end + 1].language), blocks[end])
        if one_line(above.text).endswith("."):
            break
        end += 1
    return Span(min(first for first, _, _ in runs), end)


_NUMBERED_BILL = re.compile(r"^(?:wetsontwerp|wetsvoorstel|projet de loi|proposition de loi)\s*\(([IVX]+|\d+)\)$", re.IGNORECASE)


def numbered_bills(blocks) -> set[str]:
    """The numbers of the bills of a file that holds several: "WETSONTWERP (I)", "WETSONTWERP (II)", behind the cover."""
    return {match.group(1).upper() for block in blocks if block.page > 1 and (match := _NUMBERED_BILL.match(one_line(block.text)))}


def is_stray(text: str) -> bool:
    return _stray(one_line(text))


def _stray(text: str) -> bool:
    return len(text.split()) <= TRAILING_WORDS and not text.endswith((".", ";", ":", "”", "\"", "»"))


# ---------------------------------------------------------------- alignment with another document

SHINGLE = 4  # words; shorter blocks are compared whole
ALIKE = 0.5  # share of a block's shingles that the other document must hold
MIN_WORDS = 30  # a best run with fewer matching words than this is no alignment
NEAR = 0.8  # a block of the other document holds a block when it holds this share of the best count of shared word runs


def words(text: str) -> list[str]:
    """The words of a block as they are compared. A hyphen between two letters is no letter: it may be a word cut at a
    line end, which the other document prints whole or cuts elsewhere."""
    return re.findall(r"[^\W_]+", _HYPHEN.sub("", unicodedata.normalize("NFC", one_line(text))).casefold())


_HYPHEN = re.compile(r"(?<=[^\W\d_])-(?=[^\W\d_])")

# What the Chamber prints around a text. A run of shared wording never crosses such a block: two documents of a dossier
# print the same address, the same names and the same dates around texts that differ. A table with two dates under each
# other would be cut there.
_ADDRESS = {("de", "kamer", "van", "volksvertegenwoordigers"), ("la", "chambre", "des", "représentants")}
_KINDS = {"wetsvoorstel", "wetsontwerp", "voorstel", "ontwerp", "voorontwerp", "proposition", "projet", "avantprojet"}  # opens a type heading ...
_KIND_WORDS = _KINDS | {"van", "wet", "bijzondere", "resolutie", "de", "loi", "spéciale", "résolution"}  # ... which holds no other words
_NEW_TITLE = re.compile(r"^\((?:nieuw opschrift|nouvel intitulé)\)$", re.IGNORECASE)  # behind the amended title an adopted text prints above its articles
# The King's order above a government bill: "De minister van Justitie is ermee belast in onze naam ...", "Nous avons arrêté et arrêtons:".
_ORDER = re.compile(r"^(?:(?:de|les?|la)\s[^.;:]*?\bminist\w+\b[^.;:]*?\b(?:belast|chargée?s?)\b[^.;:]*?\b(?:in onze naam|en notre(?: nom|,? à la chambre))\b"
                    r"|hebben wij besloten en besluiten wij\b|nous avons arrêté et arrêtons\b)", re.IGNORECASE)
_SEE = re.compile(r"^(?:zie|voir)\s*:", re.IGNORECASE)  # the list of the dossier's documents
_DOCUMENTS = re.compile(r"^Doc\.?\s+\d{2}\s+\d{4}\s*/")  # ... and the list itself: "Doc 56 0674/ (2024/2025): 001: ..."
_PLACE_AND_DATE = re.compile(rf"^(?:(?i:gegeven|gedaan|donné|fait)\s+(?:te|à)\s+[^\d;:()]{{2,30}}?|[A-ZÀ-Ý][^\d,.;:()]{{1,30}},\s*(?:le\s+|op\s+|de\s+|den\s+)?){_PRINTED}\s*[.,]?$")
_BARE_DATE = re.compile(rf"^{_PRINTED}\s*[.,]?$")
_NAME = r"(?:(?:[A-ZÀ-Ý][\w.’'-]*|van|den?|der|du|la)\s+){2,6}\([^()\d]{1,25}\)\s*"  # "Els Van Hoof (cd&v)"
_NAMES = re.compile(rf"^(?:{_NAME})+$")
_SEVERAL_NAMES = re.compile(rf"^(?:{_NAME}){{2,}}$")
_SEVERAL_DATES = re.compile(rf"^{_DATE}[\s.]+(?:{_DATE}[\s.]*(?:{_NAME})*|(?:{_NAME})+)$")  # "3 april 2026 3 avril 2026", "3 april 2026 Els Van Hoof (cd&v)"
_LONGEST_EDGE = 60  # words; more signatures than this are not printed under one text


def edges(blocks) -> set[int]:
    """The blocks that stand around a text and belong to none: the address of a resolution, a type heading
    ("WETSVOORSTEL", "PROJET DE LOI"), "Zie:" and the list of documents, the dating line, the signatures, the King's
    name, his order to present the bill and his order to publish it. A date alone, or one name with a party, is also
    printed in tables and headings: it counts beside another date or below one. The date of one language can also stand
    before the last paragraph of the other, whose own date follows (56K0272001, 56K1112001): it is no part of the text
    (stagefinder.own_blocks leaves it out), but the text goes on behind it, so it is no edge."""
    found, dates, single, title = set(), set(), {}, True  # title: no article 1 was read yet
    for i, block in enumerate(blocks):
        text = one_line(block.text)
        said = words(text)
        title = title and not opens_articles(text)
        if _DOCUMENTS.match(text):
            found.add(i)
        if not said or len(said) > _LONGEST_EDGE:
            continue
        if tuple(said) in _ADDRESS or said in (["filip"], ["philippe"]) or _SEE.match(text) or _ORDER.match(text) or _PROMULGATION.match(text) or (title and _NEW_TITLE.match(text)) or (said[0] in _KINDS and _KIND_WORDS.issuperset(said)):
            found.add(i)
        elif _SEVERAL_NAMES.match(text) or _SEVERAL_DATES.match(text) or all(_PLACE_AND_DATE.match(line.strip()) for line in block.text.strip().split("\n")) or _PLACE_AND_DATE.match(text):
            found.add(i)
            dates.add(i)
        elif _BARE_DATE.match(text):
            single[i] = range(i - 2, i + 4)
        elif _NAMES.match(text):
            single[i] = range(i - 3, i)
    bare = {i for i in single if _BARE_DATE.match(one_line(blocks[i].text))}
    kept = {i for i in bare if any(j != i and (j in dates or j in bare or j in single) for j in single[i])}
    kept -= {i for i in bare if _goes_on_in_the_other_language(blocks, i, bare)}
    names = {i for i in single if i not in bare and any(j in dates or j in kept for j in single[i])}
    return found | kept | names


OTHER_COLUMN = 12  # blocks of the second language's column between the two dates


def _goes_on_in_the_other_language(blocks, i: int, bare: set[int]) -> bool:
    j = next((j for j in range(i + 1, min(i + 1 + OTHER_COLUMN, len(blocks))) if j in bare), None)
    return (j is not None and j > i + 1 and {blocks[i].language, blocks[j].language} == {"nl", "fr"}
            and all(block.language == blocks[j].language and not _NAMES.match(one_line(block.text)) for block in blocks[i + 1:j]))


_ABBREVIATIONS = re.compile(r"afkorting(?:en)? bij de nummering|abréviations dans la numérotation", re.IGNORECASE)


def _front(blocks) -> set[int]:
    """The pages left out: the cover, and the second page when it is the list of abbreviations that every document of
    the Chamber prints behind its cover. In a short document the text itself starts on the second page."""
    second = any(b.page == 2 and _ABBREVIATIONS.match(one_line(b.text)) for b in blocks)
    return {1, 2} if second else {1}


def own_pages(blocks) -> list:
    """The blocks behind the front pages."""
    front = _front(blocks)
    return [b for b in blocks if b.page not in front]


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

    def holds(self, text: str) -> bool:
        """Whether score() is above 0, without looking for the places: a table repeats its rows thousands of times."""
        tokens = tuple(words(text))
        total = len(tokens) - SHINGLE + 1
        if total < 1:
            return bool(tokens) and tokens in self.short
        return sum(tokens[i:i + SHINGLE] in self.shingles for i in range(total)) >= ALIKE * total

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


@dataclass
class Stretch:
    """The blocks between two edges, and what of them the other document holds."""
    scored: list[tuple]  # (index of the block, *Wording.score)
    articles: bool  # the heading of an article 1 stands in it, and text in Dutch and in French
    share: float  # words held, as a share of its words (from article 1 on)

    def places(self) -> list[int]:
        """The earliest place in the other document that holds each block, for the blocks that have one."""
        return [min(places) for _, _, places, _ in self.scored if places]


def _runs(scored: list[tuple]) -> list[tuple[int, int, Span]]:
    """The runs of shared wording in one stretch, in reading order: (words in paragraphs the other document holds word
    for word, words held, span). A run grows while the words of its blocks that the other document holds (twice those of
    a paragraph it holds word for word) outnumber the words it does not hold, and ends where that balance was highest."""
    runs = []
    best, total, top, same, held, opened = None, 0, 0, 0, 0, 0
    for i, gain, _, whole in scored:
        if total <= 0:
            runs.append(best)
            best, total, top, same, held, opened = None, 0, 0, 0, 0, i
        total += 2 * gain if whole else gain  # a word-for-word paragraph outweighs a reworded one beside it
        if gain > 0:
            held += gain
            same += gain if whole else 0
            if total >= top:
                top, best = total, (same, held, Span(opened, i))
    return [run for run in (*runs, best) if run is not None]


def _stretches(blocks, wording: Wording) -> list[Stretch]:
    front, around = _front(blocks), edges(blocks)
    parts: list[list[int]] = [[]]
    for i, block in enumerate(blocks):
        if block.page in front:
            continue
        if i in around:
            parts.append([])
        else:
            parts[-1].append(i)
    made = []
    for part in parts:
        scored = [(i, *wording.score(blocks[i].text)) for i in part]
        # The heading in one language is enough, since the other may be misread; the text must be in both.
        opened = next((i for i in part if any(opens_articles(line.strip()) for line in blocks[i].text.split("\n"))), None)
        # The King's preamble stands between his name and article 1, and the adopted text does not print it.
        counted = [gain for i, gain, _, _ in scored if opened is None or i >= opened]
        size = sum(abs(gain) for gain in counted)
        if size:
            bilingual = {"nl", "fr"} <= {blocks[i].language for i in part}
            made.append(Stretch(scored, opened is not None and bilingual, sum(gain for gain in counted if gain > 0) / size))
    return made


def _is_annex(stretch: Stretch, before: list[Stretch]) -> bool:
    """Whether the other document prints this stretch behind one that stands before it here: a treaty with articles of
    its own is printed after the bill that approves it, in both documents. The one before must itself be held at least
    half as well: a memorandum that quotes article 1 is not a bill with an annex."""
    mine = stretch.places()
    for other in before:
        theirs = other.places()
        if mine and theirs and other.share >= stretch.share / 2 and max(theirs) < median(mine):
            return True
    return False


def by_alignment(blocks, *others) -> Shared:
    """The run of blocks that shares its wording with the other document (or documents: the blocks of each). No run
    crosses an edge (edges()), so the document is first cut into the stretches between them. The text stands in a
    stretch with numbered articles, in two languages; of several (the memorandum that comments on the articles, the
    preliminary draft with the opinion on it, the bill, the coordinated articles) it is the one of whose words the
    other document holds the largest share, and never an annex. In that stretch, or among all when none has articles
    (a resolution), the text is the run with the most words in paragraphs the other document holds word for word: an
    explanatory memorandum quotes the bill inside its own sentences, the bill is the paragraphs themselves. Between
    equals, the later one. One paragraph is a quotation: a text in two languages has at least two."""
    wording = Wording([b for other in others for b in own_pages(other)])
    if not wording.shingles:
        raise NoAnswer("the document to align with holds no text after its first pages")
    found = [(stretch, [run for run in _runs(stretch.scored) if run[1] >= MIN_WORDS and run[2].start < run[2].end]) for stretch in _stretches(blocks, wording)]
    found = [(stretch, runs) for stretch, runs in found if runs]
    if not found:
        raise NotShared("no part of the document shares enough wording with the other document")
    with_articles = [n for n, (stretch, _) in enumerate(found) if stretch.articles]
    if with_articles:
        bills = [n for n in with_articles if not _is_annex(found[n][0], [found[m][0] for m in with_articles if m < n])]
        found = [found[max(reversed(bills), key=lambda n: found[n][0].share)]]
    stretch, run = max(((stretch, run) for stretch, runs in reversed(found) for run in reversed(runs)), key=lambda pair: pair[1][:2])
    earliest = min(other[2].start for held, runs in found for other in runs if held is stretch)
    return _ranges(blocks, stretch, run[2], earliest)


def _ranges(blocks, stretch: Stretch, span: Span, earliest: int) -> Shared:
    """The run, and how far the text may go beyond it. Behind the run stand words the other document does not hold: the
    last articles, amended, or something that is not the text; nothing in the words tells which, so the text ends
    anywhere between the last sentence held and the next edge. Before the run the text may start as early as the first
    run of the same stretch (earliest): long amended articles split the wording of one text. Above that, whatever the
    other document does not hold may belong to it (a reworded first article, a new heading), up to the edge above."""
    held = {i: gain > 0 for i, gain, _, _ in stretch.scored}
    order = list(held)
    size = {i: len(words(blocks[i].text)) for i in order}
    at = order.index(span.end)
    while span.end != order[-1] and order[at] > span.start and (size[order[at]] < SHINGLE or not held[order[at]]):
        at -= 1
    last = (order[at], order[-1])
    at = order.index(earliest)
    while at and (size[order[at - 1]] <= SHORT or not held[order[at - 1]]):
        at -= 1
    return Shared(span, (order[at], span.start), last)


def closes(blocks, last: int) -> str:
    """What is printed behind this paragraph in its language: "line" for an edge (a dating line, names, a heading), "end" for nothing more, "" for more text."""
    marks = edges(blocks)
    for i in range(last + 1, len(blocks)):
        if i in marks:
            return "line"
        other = {blocks[i].language, blocks[last].language} == {"nl", "fr"}
        if not other and words(blocks[i].text) and not is_stray(blocks[i].text):
            return ""
    return "end"


def ends_alike(blocks, last: int, other, span: tuple[int, int]) -> str:
    """What closes the version of another document (its blocks, and the first and last of them in the version) when that version ends with
    this paragraph: "line" for a closing line, "heading" where the document prints more behind it (an annex, the next section of a report), "end" for the
    end of the document; "" when it ends otherwise. The same paragraph: at least half the same words and the same last ones. It may be stored in two blocks in
    either document. That the other document holds the words somewhere says nothing about where the text ends (56K1066004)."""
    def windows(of, at: int):
        """The words of the paragraph that ends at this block, alone and with the block before it in its language."""
        mine = words(of[at].text)
        yield mine
        before = next((i for i in range(at - 1, -1, -1) if of[i].language == of[at].language and words(of[i].text)), None)
        if before is not None:
            yield words(of[before].text) + mine

    def alike(a: list[str], b: list[str]) -> bool:
        if a[-SHINGLE:] != b[-SHINGLE:]:
            return False
        a, b = _runs_of_words(a), _runs_of_words(b)
        return len(a & b) >= ALIKE * max(len(a), len(b))

    at = next((i for i in range(span[1], span[0] - 1, -1) if other[i].language in (blocks[last].language, "und") and words(other[i].text) and not is_stray(other[i].text)), None)
    if at is None or not any(alike(a, b) for b in windows(other, at) for a in windows(blocks, last)):
        return ""
    marks = edges(other)
    behind = (i for i in range(span[1] + 1, len(other)) if i in marks or words(other[i].text) and not is_stray(other[i].text))
    return "end" if (after := next(behind, None)) is None else "line" if after in marks else "heading"


def _runs_of_words(tokens: list[str]) -> set[tuple]:
    return {tuple(tokens[i:i + SHINGLE]) for i in range(max(1, len(tokens) - SHINGLE + 1))}


# ---------------------------------------------------------------- the annex behind an adopted text

ANNEX_SHARE = 0.25  # of the words from the annex on, those printed behind the bill and not in it. Legislature 56, at the start of a page: 0.37 and more in annexes, 0.02 and less elsewhere


# Tables behind the text: the share of the words behind the last article's page that are figures, and a second mark. Legislature 56:
# 0.21 and more behind the ten texts with budget or accounts tables; 0.09 to 0.19 behind headed annexes; 0.12 and less where articles go on.
FIGURES_SHARE = 0.16
FIGURES_WORDS = 1000  # without the heading of a table: fewer words are the end of an article, which can hold a few amounts
TABLE_WORDS = 50  # below the heading of a table
_TABLE = re.compile(r"^(?:tabel(?:len)?|tableau(?:x)?|staat|état)\b", re.IGNORECASE)
TABLE_WITHIN = 4  # blocks from the top of the page: "EERSTE DEEL", "PREMIÈRE PARTIE", "TABEL GEVOEGD BIJ DE WET"


class Bill:
    """A bill in its main document: the wording of its text, and of what is printed behind the line that closes it."""

    def __init__(self, blocks):
        span = by_article_run(blocks)  # NoAnswer: without the bill nothing can be said about what stands behind it
        self.text, self.behind = Wording(blocks[span.start:span.end + 1]), Wording(blocks[span.end + 1:])


def annex_start(blocks, bill: Bill | None) -> int | None:
    return min(annex_marks(blocks, bill).values(), default=None)


def annex_marks(blocks, bill: Bill | None) -> dict[str, int]:
    """The block that opens the annex printed behind an adopted text, which has no closing line, by each mark that shows one.
    It opens a page, behind the text's own last article: a page that opens with the heading of an annex; where the bill can
    be read in the main document, one from which on the text prints what the main document prints behind the bill and not in
    it; or the first page of all, when what follows is tables, told by the share of figures. The annex starts at the earliest of the three."""
    opened = [runs[0] for language in ("nl", "fr") if (runs := article_runs(blocks, language))]
    if not opened:
        return {}
    last = max(run.last for run in opened)
    headed = next((i for i in range(last + 1, len(blocks)) if _opens_page(blocks, i) and _annex_heading(blocks[i].text)), None)
    printed = _printed_behind(blocks, last, bill) if bill else None
    marks = {"heading": headed, "wording": printed, "figures": _figures_behind(blocks, last)}
    return {mark: i for mark, i in marks.items() if i is not None}


def _figures_behind(blocks, last: int) -> int | None:
    start = next((i for i in range(last + 1, len(blocks)) if _opens_page(blocks, i)), len(blocks))
    printed = [word for block in blocks[start:] for word in block.text.split()]
    figures = sum(any(c.isdigit() for c in word) and not any(c.isalpha() for c in word) for word in printed)
    if figures < FIGURES_SHARE * len(printed):
        return None
    if any(_TABLE.match(one_line(block.text)) for block in blocks[start:start + TABLE_WITHIN]):
        return start if len(printed) >= TABLE_WORDS else None
    goes_on = any(article_number(line.strip()) is not None for block in blocks[start:] for line in block.text.split("\n"))
    return start if len(printed) >= FIGURES_WORDS and not goes_on else None


def _opens_page(blocks, i: int) -> bool:
    """Whether a page opens with this block, and not in the middle of a sentence."""
    return blocks[i].page != blocks[i - 1].page and not blocks[i].text[:1].islower()


def _printed_behind(blocks, last: int, bill: Bill) -> int | None:
    """The best cut must itself open a page: the end of a last article can resemble the coordinated text behind the bill
    (56K1532006), and an annex that is not found is a disagreement to see, an article cut off is not."""
    gains = [0] * len(blocks)
    best, start, total = 0, None, 0
    for i in range(len(blocks) - 1, last, -1):
        text = blocks[i].text
        gains[i] = len(words(text)) * (bill.behind.holds(text) - bill.text.holds(text))
        total += gains[i]
        if total > best:
            best, start = total, i
    if start is None:
        return None
    while start - 1 > last and not gains[start - 1] and not _opens_page(blocks, start):  # its heading, printed otherwise in the bill
        start -= 1
    if not _opens_page(blocks, start) or best < ANNEX_SHARE * sum(len(words(b.text)) for b in blocks[start:]):
        return None
    return start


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
