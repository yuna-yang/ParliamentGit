"""A second reading of the votes of a plenary report, written apart from proceedings.votereader.

The first way parses the file into paragraphs with an HTML parser, matches each paragraph against the exact spellings
it knows and walks them with a state machine. Here the file is one string: block tags become line ends and every other
tag is dropped. Each line is then compared in a normal form of its own (no space, accents folded, lower case), so a
label is known by its words and not by its spelling:

* a marker of the body is a bracketed line of two label words, "stemming" and "vote" or "elektronische telling" and
  "comptage électronique", in either order and with a number before or after them: "(Stemming/vote 138 )",
  "(Vote/stemming 61)" and "(Elektronische telling/comptage électronique 1)" are all markers;
* every occurrence of a marker is counted, not only its number, and so are the other signs of a vote held: the
  sentence of the result ("Uitslag van de stemming / Résultat du vote"), the question whether the result of an
  earlier vote also holds, and the blocks of counts. A sign that no marker numbers is listed, never dropped;
* a heading of the annex is two label words, "naamstemming" and "vote nominatif" or the two of an electronic count,
  joined by any dash in either order, then ":" and the number, then a status in brackets if one is printed
  ("(geannuleerd/annulé)": annulled). Any line shaped like a heading (":" then digits) ends a list of names;
* a vote is also printed when a bracketed sentence of the body states it annulled ("(Stemming nr. 43 is
  geannuleerd.)", "(Le vote n° 43 est annulé.)"). The numbers marked, headed or stated annulled must run from 1 to the
  highest without a gap, up to MOST; a number above MOST is named on its own and no gap is listed up to it;
* what the body prints at a vote is read by its words too: the block of counts with its total ("Totaal/Total"), the
  sentence of an electronic count or its green lights ("Er branden 53 groene lichtjes", the figure that follows
  "erbranden"), and, in the few lines after the vote, the members who took part ("65 leden hebben deelgenomen aan de
  stemming", "65 membres ont pris part au vote") and the statement that the quorum was not reached ("Het quorum is
  niet bereikt", "Le quorum n'est (donc) pas atteint");
* in the annex, the sentence that the detail of a vote is not available ("niet beschikbaar", "pas disponible") may
  stand between its heading and its counts; and a report has no annex when it says so ("Dit verslag heeft geen
  bijlage", "Ce compte rendu n'a pas d'annexe") and no heading of a list stands in it (some reports print the
  sentence and an annex all the same).

The two ways share the stored file and the Chamber's words, and nothing else: no parser, no paragraph, no pattern, no
list of labels. The label words here are written in this module's normal form; a test fails if a pattern of the vote
reader appears in it or if it imports from the reader.

Pure: bytes in, numbers out. No name is returned, only how many are printed under each answer.
"""
from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter

COUNTER = "vote-count-0.3"

_DROP = re.compile(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->")
_BLOCK = re.compile(r"(?i)</?(?:p|h[1-6]|td|th|tr|table|div|br|li|body)\b[^>]*>")
_TAG = re.compile(r"<[^>]*>")

# The label words, in normal form. A marker names a vote or a count; the form of a count is stated by its words.
_MARK_WORDS = {frozenset(("stemming", "vote")): "", frozenset(("elektronischetelling", "comptageelectronique")): "count"}
_HEADING_WORDS = {frozenset(("naamstemming", "votenominatif")): "named", frozenset(("elektronischetelling", "comptageelectronique")): "count"}
_ANNULLED = {"geannuleerd", "annule"}
_DASHES = "-\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
_RESULT_WORDS = {"uitslagvandestemming", "resultatduvote"}
_TOLD_WORDS = ("uitslagvandetelling:", "resultatducomptage:")
_YES, _NO, _ABSTAIN, _TOTAL = {"ja", "oui"}, {"nee", "non"}, {"onthoudingen", "abstentions"}, {"totaal", "total"}
_ANSWERS = (_YES, _NO, _ABSTAIN)
_EVERY_LABEL = _YES | _NO | _ABSTAIN | _TOTAL
_GROUPS = ["n", "tot.", "f"]  # the counts per language group: the middle column is everyone
_NEAR = 3  # a sign of a vote stands within this many lines of its marker
# The words of the body after a vote, in normal form and without apostrophes: the green lights of an electronic count
# (the figure stands between the two), the members who took part (the figure stands before them), the statement that
# the quorum was not reached, and in the annex the sentence that the detail of a vote is not available. And the
# sentence that the report has no annex.
_GREEN_WORDS = ("erbranden", "groenelichtjes")
_TOOK_WORDS = ("ledenhebbendeelgenomenaandestemming", "membresontprispartauvote")
_NOT_REACHED = ("hetquorumisnietbereikt", "lequorumnestpasatteint", "lequorumnestdoncpasatteint")
_NOT_AVAILABLE = ("nietbeschikbaar", "pasdisponible")
_NO_ANNEX = ("ditverslagheeftgeenbijlage", "cecompterendunapasdannexe")
_ANNEX_TITLE = ("detailvandenaamstemmingen", "detaildesvotesnominatifs")  # the title of the annex, in either language
# The sentence of the body that states a vote annulled, "(Stemming nr. 43 is geannuleerd.)" or "(Le vote n° 43 est
# annulé.)": the words before and after the number, in normal form without "." or "°", in one language.
_ANNULLED_SAID = {("stemmingnr", "isgeannuleerd"), ("levoten", "estannule")}
# No sitting numbers this many votes (the most of one sitting of legislature 56 is 161). The series 1..n is checked up
# to here; a higher number is a misprint or a number joined to a marker, and is named on its own, never filled with gaps.
MOST = 1000


class SecondReadError(ValueError):
    """The file gives no text to count in."""


def lines(raw: bytes, encoding: str) -> list[str]:
    """The text of the file as lines, one per block of the page."""
    try:
        text = raw.decode(encoding)
    except (LookupError, UnicodeDecodeError) as exc:
        raise SecondReadError(f"cannot decode the file as {encoding!r}: {exc}") from exc
    start = re.search(r"(?i)<body\b", text)
    text = _DROP.sub(" ", text[start.start():] if start else text)
    text = _TAG.sub("", _BLOCK.sub("\x00", text.replace("\r", " ").replace("\n", " ")))
    out = [" ".join(html.unescape(part).replace("\xa0", " ").replace("\xad", "").split()) for part in text.split("\x00")]
    out = [line for line in out if line]
    if len(out) < 10:
        raise SecondReadError("the file holds almost no text")
    return out


def normal(text: str) -> str:
    """The line in the normal form of this reading: no space of any kind, accents folded, lower case."""
    folded = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in folded if not unicodedata.combining(ch) and not ch.isspace()).lower()


def _digits_at_end(text: str) -> str:
    end = len(text)
    while end and text[end - 1].isascii() and text[end - 1].isdigit():
        end -= 1
    return text[end:]


def _digits_at_start(text: str) -> str:
    end = 0
    while end < len(text) and text[end].isascii() and text[end].isdigit():
        end += 1
    return text[:end]


def marker(line: str) -> tuple[int, str] | None:
    """(number, form) of a marker of the body, form "count" when its words say so and "" when they do not; None for
    any other line. `line` is in normal form."""
    if len(line) < 4 or line[0] != "(" or line[-1] != ")":
        return None
    inner = line[1:-1]
    number = _digits_at_end(inner) or _digits_at_start(inner)
    if not number:
        return None
    words = (inner[: len(inner) - len(number)] if inner.endswith(number) else inner[len(number):]).split("/")
    if len(words) != 2 or words[0] == words[1]:
        return None
    form = _MARK_WORDS.get(frozenset(words))
    return None if form is None else (int(number), form)


def annex_heading(line: str) -> tuple[int, str, str] | None:
    """(number, form, status) of a heading of the annex, status "annulled", "" when none is printed, or the bracket as
    printed in normal form; None for any other line. `line` is in normal form."""
    if ":" not in line:
        return None
    label, after = line.rsplit(":", 1)
    number = _digits_at_start(after)
    rest = after[len(number):]
    if not number or (rest and not (rest[0] == "(" and rest[-1] == ")")):
        return None
    for dash in _DASHES:
        label = label.replace(dash, "-")
    words = label.split("-")
    if len(words) != 2 or words[0] == words[1]:
        return None
    form = _HEADING_WORDS.get(frozenset(words))
    if form is None:
        return None
    status = "annulled" if rest and set(rest[1:-1].split("/")) <= _ANNULLED else rest
    return int(number), form, status


def annulled(line: str) -> int | None:
    """The number of a vote that a bracketed sentence of the body states annulled; None for any other line. `line` is
    in normal form."""
    if len(line) < 4 or line[0] != "(" or line[-1] != ")":
        return None
    inner = line[1:-1].rstrip(".")
    start = next((k for k, ch in enumerate(inner) if ch.isascii() and ch.isdigit()), None)
    if start is None:
        return None
    number = _digits_at_start(inner[start:])
    before, after = (part.replace(".", "").replace("°", "") for part in (inner[:start], inner[start + len(number):]))
    return int(number) if (before, after) in _ANNULLED_SAID else None


def series(numbers) -> tuple[list[int], list[int]]:
    """(numbers missing from 1 to the highest of `numbers` not above MOST, the numbers above MOST in order)."""
    held = set(numbers)
    top = max((n for n in held if n <= MOST), default=0)
    return [n for n in range(1, top + 1) if n not in held], sorted(n for n in held if n > MOST)


def _heading_like(line: str) -> bool:
    """A line shaped like any heading of a list: ":" and then digits. No printed name has that shape."""
    return ":" in line and _digits_at_start(line.rsplit(":", 1)[1]) != ""


def _result_sentence(line: str) -> bool:
    parts = [part.strip(".") for part in line.split("/")]
    return bool(parts) and all(parts) and set(parts) <= _RESULT_WORDS


def _carry_question(line: str) -> bool:
    return (line.startswith("magdeuitslagvan") and "ookgelden" in line) or (line.startswith("peut-onconsidererqueleresultat") and "valable" in line)


def _plain(line: str) -> str:
    """A line in normal form without its apostrophes, straight or curly, which the report prints either way."""
    return line.replace("'", "").replace("\u2019", "")


def _told(line: str) -> int | None:
    """The figure of the sentence that states the result of an electronic count, or of its green lights; None."""
    for words in _TOLD_WORDS:
        if line.startswith(words):
            number = _digits_at_start(line[len(words):])
            return int(number) if number else None
    before, after = _GREEN_WORDS
    if line.startswith(before):
        number = _digits_at_start(line[len(before):])
        if number and line[len(before) + len(number):].startswith(after):
            return int(number)
    return None


def _took_part(line: str) -> int | None:
    """The members a sentence of the body says took part in the vote ("65 leden hebben deelgenomen aan de stemming"), or None."""
    number = _digits_at_start(line)
    return int(number) if number and line[len(number):].startswith(_TOOK_WORDS) else None


def _not_reached(line: str) -> bool:
    """The line states that the quorum was not reached."""
    plain = _plain(line)
    return any(words in plain for words in _NOT_REACHED)


def _figure(norm: list[str], at: int, labels: set) -> tuple[list[int] | None, int]:
    """The numbers printed between the two labels of one answer from line `at` ("ja", "84", "138", "54", "oui"):
    (numbers or None, lines used)."""
    if at >= len(norm) or norm[at] not in labels:
        return None, 0
    numbers, pos = [], at + 1
    while pos < len(norm) and norm[pos].isascii() and norm[pos].isdigit():
        numbers.append(int(norm[pos]))
        pos += 1
    if not numbers or pos >= len(norm) or norm[pos] not in labels:
        return None, 0
    return numbers, pos + 1 - at


def _block(norm: list[str], at: int) -> tuple[list[int] | None, int | None, int, int]:
    """(yes, no and abstain of a block of counts that starts at line `at` (the column of everyone when the block prints
    one per language group), its total where one is printed after them, the line where the block's first label stands,
    the line after the block); (None, None, start, at) when no block."""
    start = at + 3 if norm[at : at + 3] == _GROUPS else at
    pos, triple = start, []
    for labels in _ANSWERS:
        numbers, used = _figure(norm, pos, labels)
        if numbers is None or len(numbers) not in (1, 3):
            return None, None, start, at
        triple.append(numbers[len(numbers) // 2])
        pos += used
    numbers, used = _figure(norm, pos, _TOTAL)
    total = numbers[len(numbers) // 2] if numbers and len(numbers) in (1, 3) else None
    return triple, total, start, pos + (used if total is not None else 0)


def count(raw: bytes, encoding: str) -> dict:
    """{"markers": distinct vote numbers marked in the body, in order of first appearance,
        "occurrences": {number: markers printed for it in the body}, "carried": {number: of those, how many follow the
            question whether the result of an earlier vote also holds},
        "body_forms": {number: "named", "count" or "count/named"} where the body states it (a block of counts after the
            marker, the sentence of an electronic count after it, or the words of the marker),
        "lists": vote numbers headed in the annex, in printed order, "annex_forms": {number: form of its heading},
        "status": {number: status printed in brackets after its heading},
        "annulled_in_body": vote numbers that a sentence of the body states annulled, in order,
        "gaps": numbers missing from 1 to the highest number marked, headed or stated annulled (up to MOST),
        "beyond": numbers marked, headed or stated annulled that are above MOST,
        "unnumbered": [{"line", "sign", "text"}] signs of a vote held that no marker numbers,
        "at_vote": {number: [yes, no, abstain]} printed after a marker (an electronic count gives [yes, None, None]),
        "totals": {number: the total printed with the counts after a marker, where one is printed},
        "took_part": {number: the members a sentence after the vote says took part (a list when the sentences differ)},
        "no_quorum": vote numbers after which the body states that the quorum was not reached, in order,
        "in_annex": {number: [yes, no, abstain]} printed with the lists (an electronic count gives [yes, None, None]),
        "names": {number: [names under yes, under no, under abstain]} counted between the labels,
        "names_not_available": vote numbers whose heading in the annex the sentence that the detail of the vote is not
            available follows, in order,
        "no_annex": True when the report says it has no annex and neither a heading of a list nor the title of the
            annex stands in it,
        "marked_at": {number: line of the plain text of its first marker}, "headed_at": {number: line of its first heading}}."""
    rows = lines(raw, encoding)
    norm = [normal(row) for row in rows]
    body_end = next((i for i, line in enumerate(norm) if annex_heading(line)), len(norm))
    out = {"markers": [], "occurrences": Counter(), "carried": Counter(), "body_forms": {}, "lists": [], "annex_forms": {}, "status": {},
           "annulled_in_body": [], "gaps": [], "beyond": [], "unnumbered": [], "at_vote": {}, "totals": {}, "took_part": {}, "no_quorum": [],
           "in_annex": {}, "names": {}, "names_not_available": [], "no_annex": False,
           "marked_at": {}, "headed_at": {}}
    forms: dict = {}
    marked, blocks = set(), set()
    for i in range(body_end):
        found = marker(norm[i])
        if found is None:
            void = annulled(norm[i])
            if void is not None and void not in out["annulled_in_body"]:
                out["annulled_in_body"].append(void)
            continue
        number, form = found
        marked.add(i)
        if number not in out["occurrences"]:
            out["markers"].append(number)
            out["marked_at"][number] = i
        out["occurrences"][number] += 1
        if any(_carry_question(line) for line in norm[max(0, i - _NEAR) : i]):
            out["carried"][number] += 1
        stated = {form} - {""}
        triple, total, start, after = _block(norm, i + 1) if i + 1 < body_end else (None, None, i + 1, i + 1)
        told = _told(norm[i + 1]) if i + 1 < body_end else None
        if triple is not None:
            blocks.add(start)
            out["at_vote"].setdefault(number, triple)
            if total is not None:
                out["totals"].setdefault(number, total)
            stated.add("named")
        elif told is not None:
            out["at_vote"].setdefault(number, [told, None, None])
            stated.add("count")
            after = i + 2
        forms.setdefault(number, set()).update(stated)
        took = []  # the lines right after the vote, up to the next marker: who took part, and the quorum not reached
        for line in norm[after : min(body_end, after + _NEAR)]:
            if marker(line) is not None:
                break
            figure = _took_part(line)
            if figure is not None:
                took.append(figure)
            if _not_reached(line) and number not in out["no_quorum"]:
                out["no_quorum"].append(number)
        if took and number not in out["took_part"]:
            out["took_part"][number] = took[0] if len(set(took)) == 1 else sorted(set(took))
    out["body_forms"] = {n: "/".join(sorted(made)) for n, made in forms.items() if made}
    for i in range(body_end):
        line = norm[i]
        follows = any(j in marked for j in range(i + 1, min(body_end, i + 1 + _NEAR)))
        sign = ("the sentence of the result of a vote" if _result_sentence(line) and not follows else
                "the question whether the result of an earlier vote holds" if _carry_question(line) and not follows else
                "a block of counts" if line in _YES and i not in blocks and _block(norm, i)[0] is not None and norm[max(0, i - 3) : i] != _GROUPS else
                "a block of counts" if norm[i : i + 3] == _GROUPS and i + 3 not in blocks and _block(norm, i)[0] is not None else "")
        if sign:
            out["unnumbered"].append({"line": i, "sign": sign, "text": rows[i][:100]})
    i = body_end
    while i < len(norm):
        heading = annex_heading(norm[i])
        i += 1
        if heading is None:
            continue
        number, form, status = heading
        out["lists"].append(number)
        out["headed_at"].setdefault(number, i - 1)
        out["annex_forms"][number] = form if out["annex_forms"].get(number, form) == form else "/".join(sorted({form, out["annex_forms"][number]}))
        if status:
            out["status"][number] = status
        if form == "count":
            numbers, _ = _figure(norm, i, _YES)
            out["in_annex"].setdefault(number, [numbers[0] if numbers and len(numbers) == 1 else None, None, None])
            continue
        pos = i
        while pos < min(len(norm), i + _NEAR) and any(words in _plain(norm[pos]) for words in _NOT_AVAILABLE):
            pos += 1  # "Wegens technische redenen is het detail van de stemming niet beschikbaar.": the counts follow
        if pos > i and number not in out["names_not_available"]:
            out["names_not_available"].append(number)
        printed, counted = [], []
        for labels in _ANSWERS:
            numbers, used = _figure(norm, pos, labels)
            if numbers is None or len(numbers) != 1:
                break
            printed.append(numbers[0])
            pos += used
            listed = 0
            while pos < len(norm) and norm[pos] not in _EVERY_LABEL and not _heading_like(norm[pos]):
                listed += sum(1 for name in rows[pos].split(",") if name.strip())
                pos += 1
            counted.append(listed)
        if len(printed) == 3:
            out["in_annex"].setdefault(number, printed)
            out["names"].setdefault(number, counted)
    out["no_annex"] = (not out["lists"] and any(_plain(line).startswith(_NO_ANNEX) for line in norm)
                       and not any(line.startswith(_ANNEX_TITLE) for line in norm))
    out["gaps"], out["beyond"] = series(set(out["markers"]) | set(out["lists"]) | set(out["annulled_in_body"]))
    out["occurrences"], out["carried"] = dict(out["occurrences"]), dict(out["carried"])
    return out
