"""Who put an amendment sheet forward: the signature lines of the sheet against the authors of the dossier page.

Two sources printed apart by the Chamber. Under each amendment the sheet's PDF prints the names of the members who
signed it; the dossier page lists the authors of the sheet as a document, most of them with a link that carries a
member key. The first is joined to persons by name (people.names), the second by that key, and only a line without a
key by name. The two sets of persons are compared; nothing is said about one amendment.

Neither side answers when one of its names could not be joined to exactly one person: a set with a hole is no answer
to "who". The signature lines are a lower bound when the names under an amendment could not be read; an amendment that
was read and prints no name leaves no hole.

A difference is one between the two sources, and no fault of a reader, when the program can show it in both: every name
is searched for again in all stored blocks of the sheet (`places`) and in the stored dossier page (`author_lines`),
without the amendment reader, the parser of the page or the rules that join a name to a person. A printed name that no
person of the register has is such a difference too. It is joined to nobody; the register's nearest name (`nearest`) is
shown beside it.

Pure: the readings in, a verdict out. A sheet that is not compared gets the reason class of its branch
(crosscheck.rules.signatories.REASONS).
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass

from .models import AGREE, DISAGREE, UNANSWERED

VERSION = "signatories-0.3"  # 0.3: no nearest name when another person's is only one letter further; 0.2: a second search of the sheet and of the page for every name that differs; the nearest name of the register
SEARCH = "signatory-search-0.1"
LINE_MAX = 60  # characters of a signature line
NEAR_MAX, NEAR_SHARE = 3, 5  # a near name differs in at most 3 letters, and in at most one letter of five
_PAGE_CODE = re.compile(r"\b\d{2}K\d{7}\b")
_AUTHOR = re.compile(r"\(\s*(?:AUTEUR|OVERNEMER[\s-]+ONDERTEKENAAR)\s*\)", re.I)
_TITLE = re.compile(r"^(?:de heer|mevrouw|mevr|monsieur|madame|mme|m) ")
_TAG = re.compile(r"<[^>]*>")


@dataclass(frozen=True)
class Side:
    persons: frozenset  # person keys
    government: bool  # a line printed for the government, which is no person
    open: tuple  # printed texts that name a person and could not be joined to one, with the reason
    lines: int  # the lines read on this side
    incomplete: int = 0  # signature side: amendments of the sheet that were not read and have no signature line

    @property
    def answers(self) -> bool:
        return self.lines > 0 and not self.open


def plain(text: str) -> str:
    """The words of a text in small letters without accents, one space between two; a word divided over two lines is one."""
    text = text.replace("\u00ad", "")
    text = re.sub(r"(?<=[^\W\d_])-\s*\n\s*(?=[^\W\d_])", "", text)
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)).casefold()
    return " ".join(re.findall(r"[^\W\d_]+", text))


def _pattern(name: str) -> str:
    return " ?".join(plain(name).split())


def places(blocks, names) -> tuple[list, list]:
    """Where a sheet prints one of the names, in all its stored blocks (anchor, text) whatever part they are: (anchors of
    the paragraphs that print it as a signature does, on a line of its own, with or without a group in brackets; anchors
    of the other places)."""
    signed, named = [], []
    for name in filter(plain, names):
        alone, anywhere = re.compile(_pattern(name)), re.compile(rf"\b{_pattern(name)}\b")
        for anchor, text in blocks:
            if anywhere.search(plain(text)):
                rows = text.split("\n")
                rows += [f"{a}\n{b}" for a, b in zip(rows, rows[1:])]  # a line that runs on
                (signed if any(alone.fullmatch(plain(row.split("(")[0])) for row in rows) else named).append(anchor)
    return sorted(set(signed)), sorted(set(named) - set(signed))


def signs(blocks, register: dict) -> set:
    """The keys of the persons of the register who stand in a sheet as a signature does, with a group behind the name."""
    forms: dict[str, set] = {}
    for key, names in register.items():
        for name in names:
            forms.setdefault(plain(name), set()).add(key)
    return {key for _, text in blocks for row in re.split(r"[\n\t]", text) if "(" in row and len(row) <= LINE_MAX for key in forms.get(plain(row.split("(")[0]), ())}


def resembles(blocks, key: str, register: dict) -> list[str]:
    """The anchors of the paragraphs with a line that may be the signature of this person printed otherwise: a few letters
    apart, the family name first, the first name as an initial, a title before it. A line that is another person's name is
    none. Used only to keep the check from saying that somebody does not sign."""
    others = {plain(name) for other, names in register.items() if other != key for name in names}
    found = []
    for anchor, text in blocks:
        rows = [cell for row in text.split("\n") for cell in re.split(r"\t|(?<=\))", row)]
        rows += [f"{a} {b}" for a, b in zip(rows, rows[1:])]
        for row in rows:
            line = _TITLE.sub("", plain(row.split("(")[0]))
            if len(row) <= LINE_MAX and len(line.split()) >= 2 and line not in others and any(_alike(line, plain(name)) for name in register[key]):
                found.append(anchor)
                break
    return found


def _alike(line: str, name: str) -> bool:
    given, _, family = name.partition(" ")
    return (sorted(line.split()) == sorted(name.split()) or line in (f"{given[0]} {family}", f"{family} {given[0]}") or line.startswith(name + " ")
            or abs(len(line) - len(name)) <= NEAR_MAX and _distance(line, name) <= min(NEAR_MAX, len(name) // NEAR_SHARE))


def shares_a_word(printed: str, names: list) -> bool:
    """Whether a text holds a word of four letters or more of one of the names, or one a letter apart from it."""
    return any(_distance(word, other) <= 1 for word in plain(printed).split() for name in names for other in plain(name).split() if len(other) >= 4)


def author_lines(page: str, code: str) -> list[str] | None:
    """The author lines the stored dossier page prints for the document `code`, by a plain search (no HTML parser): the
    document's part of the page runs from its code to the next other code, and every line of it that ends on "(AUTEUR)" is
    one. None when the code is not on the page."""
    start = page.find(code)
    if start < 0:
        return None
    end = next((m.start() for m in _PAGE_CODE.finditer(page, start) if m.group(0) != code), len(page))
    part = re.sub(r"</?t[dr][^>]*>", "\n", page[start:end])
    return [" ".join(html.unescape(_TAG.sub(" ", row)).split()) for row in re.split(r"\n\s*\n", re.sub(r"[ \t]+", " ", part)) if _AUTHOR.search(row)]


def on_page(lines: list[str], name: str) -> list[str]:
    """The author lines that print the name ("Bea, Sample")."""
    return [line for line in lines if re.search(rf"\b{_pattern(name)}\b", plain(line))]


def broken_bracket(printed: str, register: dict) -> str:
    """The key of the one person whose full name opens a signature line with a bracket too few or too many ("Bea Sample Groep)"); "" for
    any other line. The matching of names takes such a line for no name."""
    if printed.count("(") == printed.count(")") or len(printed) > LINE_MAX:
        return ""
    line = plain(printed) + " "
    found: dict[int, set] = {}  # letters of the name -> persons: "Eva Sample Other" is not Eva Sample when both are in the register
    for key, names in register.items():
        for name in map(plain, names):
            if line.startswith(name + " "):
                found.setdefault(len(name), set()).add(key)
    best = found[max(found)] if found else set()
    return next(iter(best)) if len(best) == 1 else ""


def _distance(a: str, b: str) -> int:
    """How many letters must be put in, left out or changed to make one word of the other."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        above, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            above, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, above + (x != y))
    return row[-1]


def nearest(printed: str, register: dict) -> str:
    """The key of the one person of the register ({key: [names]}) whose name comes nearest to a printed name that nobody
    has: a few letters differ, or one of the two is the beginning of the other. "" when none does, or when another person's
    name is as near or only one letter further."""
    name = plain(printed.split("(")[0])
    if len(name.split()) < 2:
        return ""
    found: dict[int, set] = {}
    for key, forms in register.items():
        for form in forms:
            other = plain(form)
            apart = 1 if other.startswith(name + " ") or name.startswith(other + " ") else _distance(name, other)
            found.setdefault(apart, set()).add(key)
    if not found or min(found) > min(NEAR_MAX, len(name) // NEAR_SHARE):
        return ""
    best = {key for apart, keys in found.items() if apart <= min(found) + 1 for key in keys}
    return next(iter(best)) if len(best) == 1 else ""


def compare(signed: Side, listed: Side, names: dict, unsaid: frozenset = frozenset()) -> tuple[str, str, int, dict]:
    """(verdict, summary, measure, detail). `names` gives the words for a person key; `unsaid`: persons whose name stands in the
    sheet as a signature does, while the names under an amendment could not be read."""
    def said(keys) -> str:
        shown = sorted(names.get(key, key) for key in keys)
        return ", ".join(shown[:12]) + (" …" if len(shown) > 12 else "")

    if not signed.answers or not listed.answers:
        why, classes = [], []  # when both sides fail, the class is the signature side's: the order the summary names them in
        if not signed.lines:
            why.append("no signature line was read on the sheet")
            classes.append("no-signature-read")
        elif signed.open:
            why.append(f"{len(signed.open)} signature line(s) could not be joined to one person ({'; '.join(signed.open[:3])}{' …' if len(signed.open) > 3 else ''})")
            classes.append("signature-not-joined")
        if not listed.lines:
            why.append("the dossier page lists no author for the sheet")
            classes.append("no-author-listed")
        elif listed.open:
            why.append(f"{len(listed.open)} author line(s) of the dossier page could not be joined to one person ({'; '.join(listed.open[:3])}{' …' if len(listed.open) > 3 else ''})")
            classes.append("author-not-joined")
        return UNANSWERED, "Not compared: " + " and ".join(why) + ".", 0, {"reason_class": classes[0]}
    only_signed, only_listed = signed.persons - listed.persons, listed.persons - signed.persons
    detail = {"only_signed": sorted(names.get(k, k) for k in only_signed), "only_listed": sorted(names.get(k, k) for k in only_listed)}
    government = signed.government == listed.government
    if not only_signed and not only_listed and government and unsaid:
        return UNANSWERED, (f"Not compared: the names under {signed.incomplete} amendment(s) of the sheet could not be read, and the sheet prints as a signature {said(unsaid)}, "
                            "whom neither the signature lines read nor the dossier page name."), 0, {**detail, "not_read": sorted(names.get(k, k) for k in unsaid), "reason_class": "signatures-incomplete"}
    if not only_signed and not only_listed and government:
        whom = f"the same {len(signed.persons)} person(s)" if signed.persons else "no member"
        return AGREE, f"Both name {whom}{' and the government' if signed.government else ''}.", 0, detail
    if not only_signed and signed.incomplete and (government or listed.government):
        # Everything the signatures name is on the page; the page names more, and signatures are missing.
        return UNANSWERED, (f"Not compared: the dossier page lists {len(only_listed) + (not government)} author(s) no signature line names ({said(only_listed) or 'the government'}), and "
                            f"the names under {signed.incomplete} amendment(s) of the sheet could not be read, so the signatures may be incomplete."), 0, \
            {**detail, "reason_class": "signatures-incomplete"}
    parts = []
    if only_signed:
        parts.append(f"signed and not listed as author on the dossier page: {said(only_signed)}")
    if only_listed:
        parts.append(f"listed as author on the dossier page and on no signature line: {said(only_listed)}")
    if not government:
        parts.append("the government is named by " + ("the signature lines only" if signed.government else "the dossier page only"))
    summary = "; ".join(parts)
    return DISAGREE, summary[0].upper() + summary[1:] + ".", len(only_signed) + len(only_listed) + (not government), detail
