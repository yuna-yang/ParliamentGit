"""Read the individual amendments printed on an amendment sheet from its text blocks.

A Chamber amendment sheet prints each amendment in French (left) and Dutch (right):

    N° 2 de M. Loones                  Nr. 2 van de heer Loones
    Article unique                     Enig artikel
    Compléter ... comme suit:          Het ontworpen lid wordt aangevuld ..., luidende:
    “...”                              “...”
    JUSTIFICATION                      VERANTWOORDING
    ...                                ...
                Sander Loones (N-VA)

Pure: block records in, amendment records out, plus a list of things an editor should look at. Nothing is inferred
about support or outcome; a "(retiré)" / "(ingetrokken)" marker is recorded as printed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PARSER_VERSION = "amendments-0.1"

_HEAD = {
    "fr": re.compile(r"^N°\s*(\d+)\s+(?:DE|D[’'])\s*(.+)$", re.I | re.S),
    "nl": re.compile(r"^Nr\.\s*(\d+)\s+VAN\s+(.+)$", re.I | re.S),
}
_MARKER = re.compile(r"\(([^()]{3,40})\)\s*$")
_WITHDRAWN = {"fr": ("retiré", "retirés"), "nl": ("ingetrokken",)}
_JUSTIFICATION = {"fr": ("JUSTIFICATION",), "nl": ("VERANTWOORDING", "TOELICHTING")}
_TARGET = re.compile(r"^(Art\.|Article|Artikel|Enig artikel|Intitulé|Opschrift|Chapitre|Hoofdstuk|Annexe|Bijlage)(?=\s|$)", re.I)
_TITLES = re.compile(r"^(MM\.|MMES|MME|M\.|DE HEREN|DE DAMES|DE HEER|MEVROUW|MEVR\.|DHR\.)\s+", re.I)
_SIGNATURE = re.compile(r"^[^\n]{3,80}\([^()\n]{1,40}\)$")
_QUOTE_OPEN = ("“", "\"", "«", "‘")


@dataclass
class PartRec:
    language: str
    role: str  # heading | target | instruction | proposed | justification
    text: str
    anchor: str


@dataclass
class AmendmentRec:
    number: int
    sponsors_printed: dict = field(default_factory=dict)  # language -> "M. Loones"
    withdrawn_printed: dict = field(default_factory=dict)  # language -> "(retiré)"
    signatures: list = field(default_factory=list)  # [(text, anchor)]
    parts: list = field(default_factory=list)

    def text(self, language: str, role: str) -> str:
        return "\n\n".join(p.text for p in self.parts if p.language == language and p.role == role)


@dataclass
class Issue:
    key: str
    message: str
    anchor: str = ""


def sponsor_names(printed: str) -> list[str]:
    """'MM. Loones et De Roover' -> ['Loones', 'De Roover']. 'et consorts' / 'c.s.' is dropped (it names nobody)."""
    text = _TITLES.sub("", " ".join(printed.split()))
    text = re.sub(r"\s+(et consorts|c\.s\.|cs\.)$", "", text, flags=re.I)
    names = re.split(r"\s*,\s*|\s+(?:et|en)\s+", text)
    return [_TITLES.sub("", n).strip() for n in names if n.strip()]


def parse_amendments(blocks) -> tuple[list[AmendmentRec], list[Issue]]:
    """blocks: objects with .language .role .text .anchor .columns, in reading order (body blocks only matter)."""
    amendments: dict[int, AmendmentRec] = {}
    issues: list[Issue] = []
    state: dict[str, tuple[AmendmentRec, str] | None] = {"fr": None, "nl": None}  # language -> (amendment, phase)
    latest: AmendmentRec | None = None
    for b in blocks:
        if b.role != "body":
            continue
        text = b.text.strip()
        first_line = text.split("\n")[0].strip()
        if b.language in _HEAD and (m := _HEAD[b.language].match(text)):
            number = int(m.group(1))
            rest = " ".join(m.group(2).split())
            marker = _MARKER.search(rest)
            am = amendments.setdefault(number, AmendmentRec(number=number))
            if b.language in am.sponsors_printed:
                issues.append(Issue(f"duplicate-{number}-{b.language}", f"amendment {number} has two {b.language} headings", b.anchor))
            if marker:
                am.withdrawn_printed[b.language] = marker.group(0).strip() if marker.group(1).casefold() in _WITHDRAWN[b.language] else ""
                if not am.withdrawn_printed[b.language]:
                    issues.append(Issue(f"marker-{number}-{b.language}", f"amendment {number}: unrecognised marker {marker.group(0)!r} in the heading", b.anchor))
                rest = rest[: marker.start()].strip()
            am.sponsors_printed[b.language] = rest
            am.parts.append(PartRec(b.language, "heading", text, b.anchor))
            state[b.language] = (am, "target")
            latest = am
            continue
        if b.language == "und":
            if latest is not None and b.columns == 1 and _SIGNATURE.match(text):
                latest.signatures.append((text, b.anchor))
            continue
        current = state.get(b.language)
        if current is None:
            continue  # cover page and other text before the first amendment
        am, phase = current
        if first_line.upper() in _JUSTIFICATION.get(b.language, ()):
            state[b.language] = (am, "justification")
            continue
        if phase == "target":
            if _TARGET.match(first_line) and len(text) <= 120:
                am.parts.append(PartRec(b.language, "target", text, b.anchor))
                state[b.language] = (am, "body")
                continue
            issues.append(Issue(f"target-{am.number}-{b.language}", f"amendment {am.number} ({b.language}): no target line (article) found after the heading", b.anchor))
            phase = "body"
            state[b.language] = (am, "body")
        if phase == "body":
            opened = am.text(b.language, "proposed") != ""
            role = "proposed" if (text.startswith(_QUOTE_OPEN) or opened) else "instruction"
            am.parts.append(PartRec(b.language, role, text, b.anchor))
        else:
            am.parts.append(PartRec(b.language, "justification", text, b.anchor))
    result = [amendments[n] for n in sorted(amendments)]
    for am in result:
        for lang in ("fr", "nl"):
            if lang not in am.sponsors_printed:
                issues.append(Issue(f"heading-{am.number}-{lang}", f"amendment {am.number}: no {lang} heading found"))
            elif not am.text(lang, "instruction") and not am.text(lang, "proposed"):
                issues.append(Issue(f"empty-{am.number}-{lang}", f"amendment {am.number} ({lang}): no amending text found"))
        if set(am.withdrawn_printed.get(l, "") != "" for l in am.sponsors_printed) == {True, False}:
            issues.append(Issue(f"withdrawn-{am.number}", f"amendment {am.number}: withdrawal marker printed in one language only"))
    if result and [a.number for a in result] != list(range(result[0].number, result[0].number + len(result))):
        issues.append(Issue("numbering", f"amendment numbers are not consecutive: {[a.number for a in result]}"))
    return result, issues
