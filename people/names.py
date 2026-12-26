"""Which person of a legislature a printed name is: the rules, without the database.

A document prints a name in one of several ways: "Bea Sample (Groep)" under an amendment, "Sample" or "B. Sample" in
its heading, "Sample Bea" in the annex of a vote. `match` joins such a name to a person of the roster of that
legislature when exactly one person fits, and to nobody otherwise.

Only typography is set aside: case, accents, spaces, hyphens and apostrophes, the order of family and given name, a
courtesy title, the group a signature line prints in brackets. Spelling is never corrected: "Sampel" is another name.
A fit is one of
  - the full name: the printed letters are a person's given and family name, in either order;
  - the family name alone: the printed letters are a person's family name;
  - an initial with the family name: "B. Sample", "Sample B.", "J.-L. Sample".
Two persons that fit are two candidates and no match: a family name two members share, or "Michel Mathieu" beside
"Mathieu Michel". A name printed under a title of the government ("De minister van Justitie, …") is the government's
signature and is never joined to a member, whoever bears that name.

Nothing here knows who is right: the outcome is the software's, and is stored and shown as not checked by an editor.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

METHOD_VERSION = "namematch-0.1"
ORIGIN = "software"  # as in the data files: found by software, checked by no editor
ORIGIN_WORDS = "matched by software, not checked by an editor"

MATCHED, AMBIGUOUS, GOVERNMENT, NOT_A_NAME, NONE = "matched", "ambiguous", "government", "not-a-name", "none"
STATUSES = [
    (MATCHED, "one person of the legislature has this name"),
    (AMBIGUOUS, "not matched: several persons of the legislature fit this name"),
    (GOVERNMENT, "not matched: printed with a title of the government"),
    (NOT_A_NAME, "not matched: the printed text is not a name"),
    (NONE, "not matched: no person of the legislature has this name"),
]
FULL, INITIAL, FAMILY = "full-name", "initial", "family-name"
_STRENGTH = {FULL: 0, INITIAL: 1, FAMILY: 2}
NAME_MAX_WORDS = 6

_BRACKET = re.compile(r"^(?P<name>[^()]+?)\s*\((?P<label>[^()]*)\)[^\w\s()]{0,2}$")
_AND_OTHERS = re.compile(r"\s+(?:c\.\s?s\.?|cs\.|et\s+consorts|en\s+consorten)$", re.I)
# "M." and "MM." are left alone: before a family name they may be an initial, and the amendment reader has already
# taken them off a heading.
_COURTESY = re.compile(r"^(?:(?:van|de|du)\s+)?(?:de\s+)?(?:heren|heer|dames|mevrouw|me-\s?vrouw|meneer|mevr\.|dhr\.|mmes|mme|madame|monsieur)\.?\s+(?=\S)", re.I)
_GOVERNMENT = re.compile(
    r"^(?:De|La|Le)\s+(?:(?:vice-?\s?)?eerste\s?minister|(?:vice-?\s?)?premi[eè]re?\s+ministre|minister|ministre|staatssecretaris|"
    r"secr[ée]taire\s+d[’']\s?[ÉEée]tat)\b.*,\s*(?P<name>[^,]+)$", re.I)
_PARTICLES = frozenset({"de", "den", "der", "van", "von", "le", "la", "du", "des", "ter", "ten", "te", "el", "al", "di", "da", "dos", "'t", "’t", "d'", "d’"})
_INITIAL = re.compile(r"^(?:[^\W\d_]\.-?)+$|^[^\W\d_]$")
_NOT_IN_A_NAME = re.compile(r"[\d“”\"«»:;?!=/%§•…()\[\]]")


@dataclass(frozen=True)
class Candidate:
    """One person of a roster: the key, and every (family name, given name) the sources print for the person."""

    key: str
    forms: tuple

    @property
    def display(self) -> str:
        family, given = self.forms[0]
        return f"{given} {family}".strip()


@dataclass(frozen=True)
class Outcome:
    status: str
    person: str = ""  # the key of the person, when matched
    how: str = ""  # which fit, when matched
    reason: str = ""
    candidates: tuple = ()  # keys of the persons that fit (ambiguous) or come near (none)
    name: str = ""  # the name within the printed text: without title, group and "c.s."
    label_printed: str = ""  # what a signature line prints in brackets after the name
    method: str = METHOD_VERSION


def letters(text: str) -> str:
    """The letters of a text, without case and accents; nothing else of it."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", text.casefold()) if ch.isalpha())


def split_listed(name_raw: str) -> tuple[str, str]:
    """(family, given) from a dossier page's author line, which prints "Given, Family"."""
    given, comma, family = name_raw.partition(",")
    given, family = " ".join(given.split()), " ".join(family.split())
    if not (comma and given and family):
        raise ValueError(f"{name_raw!r} is not printed as 'given name, family name'")
    return family, given


def split_register(short_name: str) -> tuple[str, str]:
    """(family, given) from the register's "Family, Given (initials of other given names)"."""
    text = re.sub(r"\s*\([^()]*\)\s*$", "", " ".join(short_name.split()))
    family, comma, given = text.partition(",")
    family, given = family.strip(), given.strip()
    if not (comma and given and family):
        raise ValueError(f"{short_name!r} is not printed as 'family name, given name'")
    return family, given


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s\-‐‑]+", text) if w]


def _reads_as_a_name(name: str) -> bool:
    """Up to six words, each capitalised or a particle of a name, and no digit, quotation mark or other sign of a sentence."""
    tokens = name.split()
    if not tokens or len(tokens) > NAME_MAX_WORDS or _NOT_IN_A_NAME.search(name):
        return False
    capital = False
    for token in tokens:
        bare = re.sub(r"^[dDlL][’']", "", token)
        if bare[:1].isupper():
            capital = True
        elif token.casefold() not in _PARTICLES:
            return False
    return capital


def _fit(name: str, family: str, given: str) -> str:
    """How the printed name fits one name form of a person; empty when it does not."""
    printed, fam, giv = letters(name), letters(family), letters(given)
    if not printed or not fam:
        return ""
    if giv and printed in (giv + fam, fam + giv):
        return FULL
    if printed == fam:
        return FAMILY
    tokens = name.split()
    initials = [letters(t) for t in tokens if _INITIAL.match(t)]
    rest = "".join(letters(t) for t in tokens if not _INITIAL.match(t))
    if initials and rest == fam and giv:
        given_initials = "".join(letters(w)[:1] for w in _words(given))
        if given_initials.startswith("".join(initials)):
            return INITIAL
    return ""


def _fits(name: str, roster) -> dict:
    """{key: strongest fit} for the persons of the roster the printed name fits."""
    found = {}
    for person in roster:
        hows = [how for how in (_fit(name, family, given) for family, given in person.forms) if how]
        if hows:
            found[person.key] = min(hows, key=_STRENGTH.get)
    return found


def _near(name: str, roster) -> tuple[list, list]:
    """Persons that come near a name nobody has: (same family name with another given name, the printed words are part of a longer name)."""
    tokens = name.split()
    printed = {letters(w) for w in _words(name)} - {""}
    same_family, part = [], []
    for person in roster:
        families = {letters(family) for family, _ in person.forms}
        if any(letters("".join(tokens[i:])) in families or letters("".join(tokens[:i])) in families for i in range(1, len(tokens))):
            same_family.append(person)
            continue
        for family, given in person.forms:
            whole = {letters(w) for w in _words(f"{family} {given}")} - {""}
            if printed and printed < whole:
                part.append(person)
                break
    return same_family, part


def _named(persons) -> str:
    return ", ".join(sorted(p.display for p in persons))


def match(printed: str, roster, legislature: int) -> Outcome:
    """The person of `roster` (Candidates of one legislature) that the printed name is, when exactly one fits."""
    roster = sorted(roster, key=lambda p: p.key)
    text = " ".join(printed.split())
    if not text:
        return Outcome(NOT_A_NAME, reason="Nothing is printed.")
    minister = _GOVERNMENT.match(text)
    if minister and _reads_as_a_name(minister.group("name").strip()):
        return Outcome(GOVERNMENT, name=minister.group("name").strip(),
                       reason="Printed with a title of the government. A member of the government signs for the government and is joined to no member, "
                              "whoever bears the name.")
    label = ""
    bracket = _BRACKET.match(text)
    if bracket:
        text, label = bracket.group("name").strip(), bracket.group("label").strip()
    name = _AND_OTHERS.sub("", text).strip()
    found = _fits(name, roster)
    if not found and _COURTESY.match(name):
        name = _COURTESY.sub("", name).strip()
        found = _fits(name, roster)
    by_key = {p.key: p for p in roster}
    if len(found) == 1:
        (key, how), = found.items()
        reason = {FULL: f"The printed name is the full name of exactly one person of legislature {legislature}.",
                  FAMILY: f"The printed name is the family name of exactly one person of legislature {legislature}; no given name is printed.",
                  INITIAL: f"The printed initial and family name fit exactly one person of legislature {legislature}."}[how]
        return Outcome(MATCHED, person=key, how=how, reason=reason, name=name, label_printed=label)
    if found:
        keys = tuple(sorted(found))
        return Outcome(AMBIGUOUS, candidates=keys, name=name, label_printed=label,
                       reason=f"The printed name fits {len(keys)} persons of legislature {legislature} ({_named(by_key[k] for k in keys)}); it is joined to none of them.")
    if not _reads_as_a_name(name):
        return Outcome(NOT_A_NAME, name=name, label_printed=label, reason="The printed text does not read as a name: the reading of the document took other text for one.")
    same_family, part = _near(name, roster)
    base = f"No person of legislature {legislature} has this name in the stored sources."
    if same_family:
        return Outcome(NONE, candidates=tuple(sorted(p.key for p in same_family)), name=name, label_printed=label,
                       reason=f"{base} The family name is that of {_named(same_family)}, printed here with another given name.")
    if part:
        return Outcome(NONE, candidates=tuple(sorted(p.key for p in part)), name=name, label_printed=label,
                       reason=f"{base} The printed words are part of a longer name the sources print: {_named(part)}.")
    return Outcome(NONE, name=name, label_printed=label, reason=base)
