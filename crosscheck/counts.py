"""A second way to count what changed between two versions of a text, from the stored lines of both.

It answers the question the first way (legislation.diffing) answers, by the same definitions and with none of its code:
how a block is cut into paragraphs, how a heading and its note are read, how alike two paragraphs are and which are
paired are all worked out here again, by other procedures. The definitions:

- two paragraphs are the same when they hold the same letters with their accents, digits and punctuation in the same
  order; spaces, capitals, the kind of quotation mark, and a hyphen between two letters or at the end of a word are left out;
- the number of a division belongs to the title under it, and the division is judged by that title;
- the note "(vroeger art. 3)" names the partner of its article; "(nieuw)" says that it has none in a text without notes;
- the others are paired in order: the most identical pairs, then the most pairs at least half alike (twice the longest
  sequence of words both hold, by the words of both), then the highest similarity;
- of what is left, as many as possible of those at least four fifths alike are paired in any order: they have moved;
- a note at the foot of a page and the number that calls it are no part of the text, and a paragraph cut by a page is one.

Both ways start from the same two versions, as located by the site. Pure: two lists of blocks in, five counts out.
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from itertools import accumulate
from typing import NamedTuple

PAIRER = "second-count-0.3"
ALIKE, ELSEWHERE = 500, 800  # thousandths two paragraphs must be alike to be one paragraph, in order and out of it

_PLAIN = {ord(a): b for a, b in zip("’‘“”«»", "''\"\"\"\"")} | {0xAD: None, 0x2010: "-", 0x2011: "-"}


def _letters(text: str) -> str:
    """The text without the hyphens that do not count: one that follows a letter and stands before a letter, a space or the end."""
    out = []
    for n, char in enumerate(text):
        if char == "-" and n and text[n - 1].isalpha() and (n + 1 == len(text) or text[n + 1].isalpha() or text[n + 1].isspace()):
            continue
        out.append(char)
    return "".join(out)


def same(text: str) -> str:
    """The form in which two paragraphs are the same paragraph."""
    return "".join(_letters(unicodedata.normalize("NFC", text).translate(_PLAIN)).casefold().split())


def words(text: str) -> list[str]:
    text = _letters(unicodedata.normalize("NFKC", text).translate(_PLAIN)).casefold()
    return "".join(char if char.isalnum() else " " for char in text).split()


# Headings, read from left to right without a pattern.
_KIND = {"art": "article", "artikel": "article", "article": "article", "hoofdstuk": "chapter", "chapitre": "chapter", "titel": "title", "titre": "title", "boek": "book",
         "livre": "book", "afdeling": "section", "section": "section", "onderafdeling": "subsection", "sous-section": "subsection"}
_SEVERAL = {"artikelen": "article", "articles": "article"}  # in a note: "(anciens articles 7 et 8)", the first one named
_FORMER = ("vroeger", "vroegere", "ancien", "ancienne", "anciens", "anciennes")
_ORDINAL, _SUFFIX = ("er", "re", "ère"), ("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies")
_VALUE = dict(i=1, v=5, x=10, l=50, c=100)
NEW = ("new", "")


class Heading(NamedTuple):
    name: tuple[str, str]
    former: tuple[str, str] | None  # the name the note gives, NEW for "(nieuw)"
    rest: str


def _numbered(text: str, kinds: dict[str, str] = _KIND) -> tuple[tuple[str, str], str] | None:
    """(kind, number) at the start of a text and what follows it: "Hoofdstuk IIbis (nieuw)" gives ("chapter", "2bis"), " (nieuw)"."""
    end = next((n for n, char in enumerate(text) if not (char.isalpha() or char == "-")), len(text))
    kind = kinds.get(text[:end].casefold())
    left = text[end:].removeprefix(".").lstrip()
    if kind is None or not left:
        return None
    end = next((n for n, char in enumerate(left) if not char.isalnum()), len(left))
    run, left = left[:end].casefold(), left[end:]
    size = next((n for n, char in enumerate(run) if not char.isdecimal()), len(run))
    if size:
        number, tail = run[:size], run[size:]
        if tail and tail not in _ORDINAL + _SUFFIX and not (len(tail) == 1 and tail.isascii()):
            return None
    else:
        tail = next((s for s in ("", *_ORDINAL, *_SUFFIX) if run.endswith(s) and run != s and set(run[:len(run) - len(s)]) <= set(_VALUE)), None)
        if tail is None:
            return None
        values = [_VALUE[char] for char in run[:len(run) - len(tail)]]
        number = str(sum(v if n + 1 == len(values) or v >= values[n + 1] else -v for n, v in enumerate(values)))
    if not tail:  # "Art. 3 bis"
        after = left.lstrip()
        tail = next((s for s in _ORDINAL + _SUFFIX if after[:len(s)].casefold() == s and not after[len(s):len(s) + 1].isalnum()), "")
        if tail:
            left = after[len(tail):]
    number += "" if tail in _ORDINAL else tail
    while left[:1] in tuple("./:") and left[1:2].isdecimal():
        end = next((n for n in range(1, len(left)) if not left[n].isalnum()), len(left))
        number, left = number + left[:end].casefold(), left[end:]
    return (kind, number), left


def heading(text: str) -> Heading | None:
    """The heading a paragraph opens with. A number the sentence goes on from is a reference:
    "Artikel 12 van de wet", "Hoofdstuk 4, afdeling 2, en"."""
    text = " ".join(text.split())
    found = _numbered(text) if text[:1].isupper() else None
    if found is None:
        return None
    (name, rest), former = found, None
    inside = rest.strip()[1:] if rest.strip().startswith(".") else rest.strip()
    inside = inside.lstrip()
    if inside.startswith("(") and ")" in inside:
        note, _, after = inside[1:].partition(")")
        first, _, named = note.strip().partition(" ")
        if note.strip().casefold() in ("nieuw", "nouveau", "nouvelle"):
            former, rest = NEW, after
        elif first.casefold() in _FORMER and (known := _numbered(named.strip(), _KIND | _SEVERAL)):
            former, rest = known[0], after
    rest = rest.strip(" .")
    refers = rest[:1].islower() if name[0] == "article" else rest.lstrip("–—- ")[:1].islower() or rest[:1] in (",", ";")
    return None if refers else Heading(name, former, rest)


def _bare(text: str) -> str:
    """The kind of a heading that stands alone, "" for any other text."""
    found = heading(text)
    return found.name[0] if found and not found.rest else ""


def _line(rows: list[str]) -> str:
    text = ""
    for row in rows:
        text += row if not text or text.endswith("-") else " " + row
    return text


# A number that calls a note, found letter by letter.
_CLOSING = "”»\"')]"  # and "’", which is an apostrophe as often
_LENGTHS = ("m", "km", "cm", "dm", "mm", "hm")
_FORMULAS = ("CO", "NO", "SO", "PM", "CH", "NH", "SF")
_MONTHS = set("januari februari maart april mei juni juli augustus september oktober november december janvier février mars avril mai juin juillet août septembre "
              "octobre novembre décembre".split())
_HAVE_NUMBERS = set("art artikel artikelen article articles boek livre titel titre hoofdstuk chapitre afdeling section onderafdeling deel partie bijlage bijlagen annexe annexes "
                    "tabel tableau punt punten point points paragraaf paragraphe lid alinéa alinéas nr no euro".split())


def _word_before(text: str, end: int) -> str:
    start = end
    while start and text[start - 1].isalpha():
        start -= 1
    return text[start:end]


def _closing(text: str, end: int) -> bool:
    """Whether the character before this place closes something: not an opening mark, nor the apostrophe of "d'1 million"."""
    if end < 2 or text[end - 1] not in _CLOSING + "’":
        return False
    mark, rest = text[end - 1], text[:end - 1]
    if mark == "»":
        return rest.strip() != ""
    if rest[-1].isspace() or mark in "'\"" and rest[-1] in "([{«“„‘":
        return False
    figures = rest.rstrip("0123456789")
    if mark in "’'" and figures != rest and figures.rstrip()[-1:] == "°":  # "51°35’12”"
        return False
    word = _word_before(rest, len(rest)).casefold()
    return mark not in "’'" or not (len(word) == 1 or word.endswith(("qu", "aujourd")))


def _dated(text: str, end: int) -> bool:
    """Whether a month and its year end here."""
    *_, month, year = ["", "", *text[max(0, end - 40):end].split()]
    return text[end - 1:end].isdecimal() and month[-1:].isalpha() and year.isdecimal() and len(year) == 4 and year[:2] in ("19", "20") and (_runs(month) or [""])[-1].casefold() in _MONTHS


def _acts(text: str) -> list[str]:
    """What stands in a text in figures and strokes: "2016/679"."""
    return [found.strip("/") for found in "".join(char if char.isdecimal() or char == "/" else " " for char in text).split()]


def _touches(text: str, at: int, number: str, runs: set[str], named: set[str], alone: bool) -> bool | None:
    """Whether a number that starts here is set against what a call stands behind: a word, a date, a closing mark, the number
    of an act, or a stop after a word, a date or such a mark; None when that cannot be told but may be. runs: the words and
    acts of the document; named: the words it prints with a number that no note has; alone: the number stands nowhere else on
    this page, so an abbreviation the document never prints bare calls the note."""
    before = text[at - 1] if at else " "
    if before in ";:,!?.":
        word = _word_before(text, at - 1)
        if not word:
            return _closing(text, at - 1) or _dated(text, at - 1)
        start = at - 1 - len(word)
        if start and text[start - 1].isdecimal():
            return False
        follows = text[at + len(number):].lstrip()[:1]
        if before != ".":
            return True
        if len(word) < 4 or word[-1].isupper():
            return False
        return None if follows in tuple(",;§") or follows.islower() else True  # "artikel.2, § 1": it may be either
    if _closing(text, at):
        return True
    if before.isdecimal():
        if _dated(text, at):
            return True
        act = (_acts(text[max(0, at - 40):at]) or [""])[-1]
        one, stroke, other = act.partition("/")
        newer = len(one) == 4 and one[:2] in ("19", "20") and len(other) in (3, 4)
        older = 1 <= len(one) <= 4 and len(other) == 4 and other[:2] in ("19", "20")
        if not stroke or not one.isdecimal() or not other.isdecimal() or not (newer or older):
            return False
        return True if act in runs else False if len(other) == 3 else None  # "2016/6791" is an act as often as 2016/679 with a call
    word = _word_before(text, at)
    if word == "s" and at > 1 and text[at - 2] in "’'":
        return True
    if len(word) < 2 or word in _LENGTHS or word.casefold() in _HAVE_NUMBERS or word + number in named:
        return False
    if word[-2:] in _FORMULAS and not word[-3:-2].isupper():
        return False
    return not word[-1].isupper() or word in runs or alone


def _places(text: str, number: str, runs: set[str], named: set[str], alone: bool) -> list[tuple[int, bool | None]]:
    """Where the number may call its note, and whether it does (None: cannot be told)."""
    found, at = [], text.find(number)
    while at >= 0:
        after = text[at + len(number):at + len(number) + 2]
        ends = not (after[:1].isalnum() or after[:1] in tuple("_°%") or after[:1] in tuple(".,/:") and after[1:].isdecimal())
        calls = ends and _touches(text, at, number, runs, named, alone)
        if calls is not False:
            found.append((at, calls))
        at = text.find(number, at + 1)
    return found


def _note_numbers(text: str) -> set[str]:
    """The numbers with which the lines of a note open."""
    out = set()
    for row in text.split("\n"):
        row = row.strip().removeprefix("(").removeprefix("[")
        size = next((n for n, char in enumerate(row) if not char.isdecimal()), len(row))
        if 1 <= size <= 3 and row[size:size + 1] not in tuple(".,/°%"):
            out.add(row[:size])
    return out


def without_notes(own: list[tuple], page_blocks: list[tuple]) -> list[tuple]:
    """A version without its notes: (anchor, page, lines) for its blocks (anchor, page, role, lines). page_blocks: all blocks of the
    document as (anchor, page, role, language, text). The number of a note is taken out where it is set against
    one word of its page in one language (a block without one counts in both); where against two, nobody can say which
    calls the note."""
    numbers: dict[int, set[str]] = {}
    for _, page, role, _, text in page_blocks:
        if role == "footnote":
            numbers[page] = numbers.get(page, set()) | _note_numbers(text)
    runs: set[str] = set()
    named: set[str] = set()
    printed: dict[tuple, int] = {}
    for _, page, role, language, text in page_blocks if numbers else ():
        for figures in "".join(char if char.isdecimal() else " " for char in text).split() if role == "body" else ():
            printed[page, language, figures] = printed.get((page, language, figures), 0) + 1
        runs.update(_acts(text) if role == "body" else ())
        for run in _runs(text) if role == "body" else ():
            runs.add(run)
            letters = run.rstrip("0123456789")
            if letters.isalpha() and run[len(letters):] not in numbers.get(page, {""}) and run != letters:
                named.add(run)
    holders: dict[tuple, list[tuple]] = {}
    for anchor, page, role, language, text in page_blocks:
        for number in numbers.get(page, ()) if role == "body" else ():
            holders.setdefault((page, language, number), []).extend((anchor, sure) for _, sure in _places(text, number, runs, named, printed.get((page, language, number)) == 1))
    calls: dict[str, list[tuple]] = {}
    for (page, language, number), anchors in holders.items():
        beside = sum(len(there) for (p, other, n), there in holders.items() if (p, n) == (page, number) and other != language and "und" in (language, other))
        if len(anchors) == 1 and not beside and anchors[0][1]:
            calls.setdefault(anchors[0][0], []).append((number, printed.get((page, language, number)) == 1))
    out = []
    for anchor, page, role, lines in own:
        if role == "footnote":
            continue
        cuts = {at: len(number) for number, alone in calls.get(anchor, ()) for at, sure in _places(lines, number, runs, named, alone) if sure}
        for at in sorted(cuts, reverse=True):  # all found before any is taken out
            lines = lines[:at] + lines[at + cuts[at]:]
        out.append((anchor, page, lines))
    return out


# What a page cut leaves: the words with which a French or Dutch sentence starts, and those on which none ends.
_STARTERS = set("le la les l un une des du de d ce cet cette ces il elle ils elles on si lorsque lorsqu pour dans en au aux à par sur sans sauf sous tout toute tous "
                "toutes chaque aucun aucune quand après avant est sont ne het een op bij voor van met als indien wanneer tenzij deze dit die dat elke elk iedere "
                "ieder onder onverminderd na tot te ten ter door zodra er om aan uit over alle geen ingeval behoudens".split())
_HANGING = set("le la les l un une des du de d au aux à par sur sans dans pour entre mot mots phrase et ou het een van in op bij voor met tot te door aan "
               "tussen woord woorden zin en of".split())
_FULL_LINE = 0.7  # of the longest line of the page: a shorter last line ends its paragraph
_REFERRING = ("van", "du", "tot", "en", "et", "à")
_DIVISIONS = ("deel", "partie", "ondertitel", "sous-titre")
_ORDINALS = ("bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies")
_TITLED = ("tabel", "tableau", "bijlage", "bijlagen", "annexe", "annexes", "figuur", "figure")


def _runs(text: str) -> list[str]:
    """The runs of letters and figures of a text, as printed."""
    return "".join(char if char.isalnum() else " " for char in text).split()


def _number(text: str) -> str:
    """A number without "bis" and the like behind it."""
    return next((text[:-len(end)] for end in sorted(_ORDINALS, key=len, reverse=True) if text.endswith(end)), text)


def _marked(text: str, above: str) -> bool:
    """Whether the text opens with the mark of a list, a point or a numbered paragraph. "6° van de wet" is a reference, unless
    the text over it ends in the "or" or "and" of a list."""
    first, *further = text.split()
    if first[0] in "•●▪∙" or first in ("–", "—", "-", "*"):
        return True
    if first[0] == "§":
        number, *further = (first[1:], *further) if first[1:] else further or [""]
        if not number[:1].isdecimal():
            return False
        main, _, part = number.rstrip(".").partition("/")
        if part and not _number(part).isdecimal():
            return False
        plain = main + part
        return plain.isalnum() and (number.endswith(".") and not number.endswith("..") or plain == number.replace("/", "", 1) and bool(further) and further[0].lstrip("“\"")[:1].isupper())
    ended, opened = first[-1] in ".)", first[0] == "("
    core = first[opened:len(first) - ended]
    if opened and first[-1] != ")":
        return False
    if core and set(core) <= set("IVXLC") and ended or first[-1] == ")" and core and set(core) <= set("ivx"):
        return True
    if core.isascii() and core.isalpha():
        return ended and len(core) <= (1 if opened else 2)
    if not ended and len(core) in (2, 3) and core[-1] == "°" and core[:-1].isascii() and core[:-1].isalpha():
        return True
    if opened:
        return core.isdecimal() and len(core) < 4
    main, slash, rest = core.partition("/")
    if slash and not _number(rest).isdecimal():
        return False
    degree = "°" in main
    digits, _, suffix = main.partition("°")
    if degree and _number(suffix):
        return False
    parts = (_number(digits)).split(".")
    if not all(part.isdecimal() and len(part) < 4 for part in parts):
        return False
    if degree:
        refers = not ended and not suffix and digits.isdecimal() and bool(further) and "".join(char if char.isalnum() else " " for char in further[0]).split()[:1] in [[word] for word in _REFERRING]
        return not refers or above[-1].isalpha() and _runs(above)[-1].casefold() in ("en", "of", "et", "ou")
    return ended or not slash and digits[-1].isdecimal() and len(parts) > 1 and all(len(part) < 3 for part in parts[1:])


def _names_part(text: str) -> bool:
    """Whether the text opens with the number of a part or a subtitle, which heading() does not read."""
    kind, *further = text.split()[:2]
    number = (_runs(further[0]) or [""])[0] if further and further[0][0].isalnum() else ""
    return kind[0].isupper() and kind.casefold() in _DIVISIONS and (number[:1].isdecimal() or number != "" and set(number.upper()) <= set("IVXLC"))


def _cut_by_page(above: str, first: str, second: str) -> bool:
    """Whether the first paragraph of a page (second) is the rest of the last one before it (first). above: what stands over that one."""
    ended = first[-1] in ".;:!?…" or first[-1] in "”\"»)" and (not second[0].islower() or first[:-1].rstrip()[-1:] in ("", *".;:!?…"))
    if ended or not any(map(str.isalpha, second)) or "\t" in first or not any(map(str.islower, first)):
        return False
    if _bare(above) not in ("", "article") or _bare(first) or (own := heading(first)) and own.name[0] != "article":
        return False
    second = second.lstrip("“”«»\"' ")
    if _runs(first.lstrip("“”«»\"' "))[0].casefold() in _TITLED and first.lstrip("“”«»\"' ")[0].isalnum() or second[0].isalnum() and _runs(second)[0].casefold() in _TITLED:
        return False
    if _marked(second, first) or _names_part(second) or heading(second) or second.casefold().startswith(("enig artikel", "article unique")):
        return False
    opens = _runs(second)[0] if second[0].isalnum() else ""
    starts = opens.casefold() in _STARTERS and opens[0].isupper() and opens[1:] == opens[1:].lower()
    return not starts or _runs(first)[-1].casefold() in _HANGING


def paragraphs(blocks: list[tuple]) -> list[str]:
    """The paragraphs of a version from its blocks (anchor, page, text with the stored line ends; without notes). A line
    that holds only the number of an article opens a paragraph and one with only the number of a division stands alone,
    unless the line before ends in a comma or a hyphen or the line after goes on in lower case. A paragraph that goes on
    in lower case after one without closing punctuation is one with it; so are the halves a page cuts, and a number with
    what it heads."""
    pieces: list[tuple[int, str, int]] = []  # page, text, length of its last line
    widest: dict[int, int] = {}
    for _, page, lines in blocks:
        widest[page] = max([widest.get(page, 0), *(len(row.strip()) for row in lines.split("\n"))])
    for _, page, lines in blocks:
        rows = [row.strip() for row in lines.split("\n") if row.strip()]
        piece: list[str] = []
        for n, row in enumerate(rows):
            kind = _bare(row)
            if kind and (n and rows[n - 1][-1] in ",-\u00ad\u2010\u2011" or n + 1 < len(rows) and rows[n + 1][0].islower()):
                kind = ""
            if kind and piece:
                pieces.append((page, _line(piece), len(piece[-1])))
                piece = []
            piece.append(row)
            if kind and kind != "article":
                pieces.append((page, row, len(row)))
                piece = []
        if piece:
            pieces.append((page, _line(piece), len(piece[-1])))
    whole: list[str] = []
    for n, (page, piece, _) in enumerate(pieces):
        if whole and (piece[0].islower() and whole[-1][-1] not in ".;:!?”\"»)…"
                      or page == pieces[n - 1][0] + 1 and pieces[n - 1][2] >= _FULL_LINE * widest[page - 1] and _cut_by_page(whole[-2] if len(whole) > 1 else "", whole[-1], piece)):
            whole[-1] = _line([whole[-1], piece])
        else:
            whole.append(piece)
    out: list[str] = []
    waiting = ""  # the kind of the number that waits for what it heads
    for text in whole:
        if waiting == "article" or waiting and heading(text) is None and not text.casefold().startswith(("enig artikel", "article unique")):
            out[-1] += " " + text
            waiting = ""
        else:
            out.append(text)
            waiting = _bare(text)
    return out


def common(first: list[str], second: list[str]) -> int:
    """The length of the longest sequence of words both hold in order, by way of the longest rising row of places (Hunt and Szymanski)."""
    places: dict[str, list[int]] = {}
    for n in range(len(second) - 1, -1, -1):
        places.setdefault(second[n], []).append(n)
    ends: list[int] = []  # the lowest place at which a row of this length can end
    for word in first:
        for n in places.get(word, ()):
            at = bisect_left(ends, n)
            ends[at:at + 1] = [n]
    return len(ends)


def _alike(left: list[list[str]], right: list[list[str]]) -> dict[tuple[int, int], int]:
    """{(earlier, later): thousandths} for all pairs at least half alike. A paragraph is first a set of numbered words ("de" the
    first time, "de" the second time), kept as the bits of a number: what two sets share is at least their common sequence."""
    known: dict[tuple[str, int], int] = {}
    seen: dict[tuple, int | None] = {}

    def bits(own: list[str]) -> int:
        times: dict[str, int] = {}
        total = 0
        for word in own:
            times[word] = times.get(word, 0) + 1
            total |= 1 << known.setdefault((word, times[word]), len(known))
        return total

    later = [(j, own, bits(own), tuple(own)) for j, own in enumerate(right)]
    out = {}
    for i, own in enumerate(left):
        mine, key = bits(own), tuple(own)
        for j, other, theirs, other_key in later:
            size = len(own) + len(other)
            if not size or 4 * (mine & theirs).bit_count() < size:
                continue
            if (key, other_key) not in seen:
                shared = common(own, other)
                seen[key, other_key] = round(2000 * shared / size) if 4 * shared >= size else None
            if seen[key, other_key] is not None:
                out[i, j] = seen[key, other_key]
    return out


def _in_order(weights: dict[int, dict[int, int]], rows: int, columns: int) -> dict[int, int]:
    """The heaviest set of pairs that do not cross: the plain table, a row for each paragraph of the earlier version."""
    table = [[0] * (columns + 1)]
    for i in range(rows):
        row = table[-1]
        if i in weights:
            row = row.copy()
            for j, weight in weights[i].items():
                row[j + 1] = max(row[j + 1], table[-1][j] + weight)
            row = list(accumulate(row, max))
        table.append(row)
    pairs, j = {}, columns
    for i in range(rows - 1, -1, -1):
        while j and table[i + 1][j] == table[i + 1][j - 1]:
            j -= 1
        if table[i + 1][j] != table[i][j]:
            j -= 1
            pairs[i] = j
    return pairs


def most(choices: dict[int, list[int]]) -> int:
    """How many can be paired at most when each has these choices and none is taken twice (depth first, each taken place asked to give way)."""
    holder: dict[int, int] = {}
    for start in choices:
        seen: set[int] = set()
        path = [(start, iter(choices[start]))]
        chosen: list[int] = []
        while path:
            place = next((p for p in path[-1][1] if p not in seen), None)
            if place is None:
                path.pop()
                if chosen:
                    chosen.pop()
                continue
            seen.add(place)
            chosen.append(place)
            if place in holder:
                path.append((holder[place], iter(choices[holder[place]])))
                continue
            for (who, _), taken in zip(path, chosen):
                holder[taken] = who
            break
    return len(holder)


def _noted(left: list[Heading | None], right: list[Heading | None]) -> tuple[dict[int, int], set[int]]:
    """{earlier: later} for the notes that name one paragraph, and the later paragraphs marked as new."""
    notes_before = any(h.former for h in left if h)
    pairs, new = {}, set()
    for j, own in enumerate(right):
        if own is None or own.former is None:
            continue
        if own.former == NEW:
            new |= set() if notes_before else {j}
            continue
        named = [i for i, h in enumerate(left) if h and own.former == (h.former or h.name)]
        if len(named) == 1:
            pairs.setdefault(named[0], j)
    return pairs, new


def count(left: list[str], right: list[str]) -> dict[str, int]:
    """{unchanged, reworded, moved, removed, added} for the paragraphs of the earlier (left) and the later (right) version."""
    forms, heads = [[same(t) for t in side] for side in (left, right)], [[heading(t) for t in side] for side in (left, right)]
    named = [[(words(h.rest) if h and h.name[0] != "article" else []) or words(t) for t, h in zip(side, own)] for side, own in zip((left, right), heads)]
    noted, new = _noted(*heads)
    out_left, out_right = set(noted), set(noted.values()) | new
    alike = _alike(*named)
    places: dict[str, list[int]] = {}
    for j, own in enumerate(forms[1]):
        places.setdefault(own, []).append(j)
    alike |= {(i, j): 1000 for i, own in enumerate(forms[0]) for j in places.get(own, ())}
    alike = {(i, j): value for (i, j), value in alike.items() if i not in out_left and j not in out_right}
    pair = 1000 * (min(len(left), len(right)) + 1)  # more than all similarities together
    identical = pair * (min(len(left), len(right)) + 2)  # more than all pairs together
    weights: dict[int, dict[int, int]] = {}
    for (i, j), value in alike.items():
        weights.setdefault(i, {})[j] = value + pair + (identical if forms[0][i] == forms[1][j] else 0)
    order = _in_order(weights, len(left), len(right))
    taken = set(order.values())
    choices: dict[int, list[int]] = {}
    for (i, j), value in alike.items():
        if value >= ELSEWHERE and i not in order and j not in taken:
            choices.setdefault(i, []).append(j)
    moved = most(choices)
    paired = [*order.items(), *noted.items()]
    unchanged = sum(1 for i, j in paired if forms[0][i] == forms[1][j])
    return {"unchanged": unchanged, "reworded": len(paired) - unchanged, "moved": moved, "removed": len(left) - len(paired) - moved, "added": len(right) - len(paired) - moved}
