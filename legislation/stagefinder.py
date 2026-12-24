"""Find, without an editor, which blocks of a document are the bill's own text.

Works from the headings and closing formulas the Chamber prints in every document of a kind. It never guesses: a
document whose marks are not found gives no version, with the reason. What it finds is stored as a version marked
"detected", and shown as such.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .pdftext import flow

FINDER_VERSION = "stagefinder-0.1"

# Type label of the main document (as printed on the Dutch page) -> the heading that opens the bill's text inside it.
MAIN_KINDS = {
    "WETSVOORSTEL": ("law", {"wetsvoorstel", "proposition de loi"}),
    "WETSONTWERP": ("royal", {"wetsontwerp", "projet de loi"}),
    "VOORSTEL VAN RESOLUTIE": ("resolution", {"voorstel van resolutie", "proposition de résolution"}),
}
_FIRST = r"(?:1|i|1er|ier|één|een|eerste|premier|première|unique)"
START = re.compile(rf"^(?:(?:hoofdstuk|titel|afdeling|boek|deel|chapitre|titre|section|livre|partie)\s+{_FIRST}\b"
                   rf"|(?:artikel|article|art\.)\s*{_FIRST}\b|enig artikel\b)")
# The same marks inside a block, for a block that begins with the royal formula and runs on into the first article.
INNER_START = re.compile(rf"\b(?:(?:hoofdstuk|titel|chapitre|titre)\s+{_FIRST}\b|(?:artikel|article)\s+{_FIRST}\b|enig artikel\b)", re.IGNORECASE)
KING = re.compile(r"^(?:filip|philippe)\b", re.IGNORECASE)  # the royal formula: "FILIP, Koning der Belgen, ..."
ADDRESS = {"de kamer van volksvertegenwoordigers", "la chambre des représentants"}  # opens the text of a resolution
GIVEN = re.compile(r"\b(?:gegeven te|donné à)\s+\w+,?\s*(?:le |de |den )?\d{1,2}\b", re.IGNORECASE)  # "Gegeven te Brussel, 6 oktober 2024"
ANNEX = re.compile(r"^(?:BIJLAGEN?|ANNEXES?)\b|^(?:Bijlage|Annexe)\s+(?:\d+|[IVX]+)\b")  # on the text as printed
DOC_REF = re.compile(r"\bdoc\s+(\d{1,3})\s+(\d{3,4})/(\d{3})\b")
MAX_BLOCKS = 4000  # a version longer than this is tables and annexes, not text a reader compares
MAX_UNDETERMINED = 0.5
CLOSING = re.compile(r"^(?:brussel|bruxelles),?\s+(?:le\s+)?\d{1,2}\b")
SAME = ("is dezelfde als", "is identiek aan", "est identique")
_DATE = re.compile(r"^\d{1,2}(?:er)?\s+\w+\s+\d{4}\.?$")
_SIGNED = re.compile(r"^(?:[^()]{2,60}\([^()]{1,25}\)\s*)+$")  # "Els Van Hoof (cd&v) Nathalie Muylle (cd&v)"
SEARCH_AFTER_HEADING = 12  # a law proposed by members starts right after its heading
SIGNED_WITHIN = 3  # the signatures follow the date under a members' bill within this many blocks


class NotFound(Exception):
    """The marks that bound the bill's text were not found; the message says which."""


@dataclass(frozen=True)
class Found:
    from_anchor: str = ""
    to_anchor: str = ""
    same_as: str = ""  # document number this document says its text is the same as
    evidence_anchor: str = ""
    label: str = ""


def norm(text: str) -> str:
    return " ".join(flow(text).split()).casefold()


def own_text(text: str, main: bool) -> str:
    """What of one block (on one line) of a detected version is the bill's text. The Chamber's PDFs sometimes run the
    royal formula into the first article and the last article into the King's closing line; a members' bill printed
    in two columns can leave the Dutch date before the French text. Empty when nothing of the block is bill text."""
    cut = GIVEN.search(text)
    if cut:
        text = text[:cut.start()].rstrip()
    if main and KING.match(text):
        inner = INNER_START.search(text)
        text = text[inner.start():] if inner else ""
    if main and _DATE.match(text.casefold()):
        return ""
    return text


def _trailing(block) -> bool:
    text = norm(block.text)
    if _DATE.match(text) or _SIGNED.match(text):
        return True
    return block.language == "und" and not text.endswith((".", ";", ":", ","))  # a page or note number, a name; not a sentence


def _end_of_members_text(blocks, texts, start: int) -> int:
    """The last block before the date and signatures that close a members' bill; what follows them (notes) is left out."""
    signed = next((i for i in range(start + 1, len(blocks))
                   if _DATE.match(texts[i]) and any(_SIGNED.match(t) for t in texts[i + 1:i + 1 + SIGNED_WITHIN])), None)
    end = len(blocks) - 1 if signed is None else signed - 1
    while end > start and _trailing(blocks[end]):
        end -= 1
    return end


def _range(blocks, start: int, end: int, label: str = "") -> Found:
    if end < start:
        raise NotFound("the text between the opening and closing marks is empty")
    size = end - start + 1
    if size > MAX_BLOCKS:
        raise NotFound(f"the text runs over {size} blocks (tables or annexes); too long to compare")
    if sum(1 for b in blocks[start:end + 1] if b.language == "und") > MAX_UNDETERMINED * size:
        raise NotFound("most of the text is tables or figures without a determinable language")
    return Found(from_anchor=blocks[start].anchor, to_anchor=blocks[end].anchor, label=label)


def _after_address(texts, start: int) -> int:
    """The address "De Kamer van volksvertegenwoordigers," is a fixed formula, printed once per language; the text follows."""
    while start < len(texts) and texts[start].rstrip(",") in ADDRESS:
        start += 1
    return start


def find_in_main(blocks, type_label: str) -> Found:
    """blocks: the document's body blocks in reading order (objects with anchor, page, language, text)."""
    kind = next((v for k, v in MAIN_KINDS.items() if type_label.upper().startswith(k)), None)
    if kind is None:
        raise NotFound(f"main documents of the kind {type_label!r} are not handled")
    family, headings = kind
    texts = [norm(b.text) for b in blocks]
    at = [i for i, t in enumerate(texts) if t in headings and blocks[i].page > 1]
    if not at:
        raise NotFound(f"no heading {sorted(headings)[-1].upper()!r} after the first page")
    if family == "royal":
        # Between the heading and the King's "Gegeven te ..." stand the royal formula and then the articles. The words
        # of the heading are printed again further on (tables of coordinated texts), so take the heading before the line.
        given = next((i for i in range(at[0] + 1, len(blocks)) if GIVEN.search(texts[i])), None)
        if given is None:
            raise NotFound("no 'Gegeven te' line after the heading")
        first = max(i for i in at if i < given) + 1
        while first < given and texts[first] in headings:
            first += 1
        # The line is printed once per language, each alone or run together with the last article; own_text() drops it.
        closing = [i for i in range(given, min(given + 3, len(blocks))) if GIVEN.search(texts[i])]
        end = closing[-1]
        while end >= first and GIVEN.match(texts[end]):  # a closing line alone in its block is outside the text
            end -= 1
        start = next((i for i in range(first, end + 1) if START.match(texts[i]) or (KING.match(texts[i]) and INNER_START.search(texts[i]))), None)
        if start is None:
            raise NotFound("no first article between the heading and the 'Gegeven te' line")
        return _range(blocks, start, end)
    first = at[-1]
    while first < len(blocks) and texts[first] in headings:  # the heading is printed once per language
        first += 1
    if first >= len(blocks):
        raise NotFound("nothing follows the heading")
    if family == "law":
        start = next((i for i in range(first, min(first + SEARCH_AFTER_HEADING, len(blocks))) if START.match(texts[i])), None)
        if start is None:
            raise NotFound("no first article or first division right after the heading")
    else:
        start = _after_address(texts, first)
        if start == first:
            raise NotFound("no address to the Chamber right after the heading")
        if start >= len(blocks):
            raise NotFound("nothing follows the address to the Chamber")
    return _range(blocks, start, _end_of_members_text(blocks, texts, start))


def find_in_adopted(blocks, legislature: int, dossier: str, number: str) -> Found:
    """legislature, dossier, number: which document this is, to read a statement that its text is the same as another
    document's ("... is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)")."""
    texts = [norm(b.text) for b in blocks]
    label = _adopted_label(blocks, texts)
    start = next((i for i, t in enumerate(texts) if blocks[i].page > 1 and (START.match(t) or t.rstrip(",") in ADDRESS)), None)
    if start is None:
        for i, t in enumerate(texts):
            if any(phrase in t for phrase in SAME):
                # The sentence may run on into the next block (two language columns read as one).
                named = {m.group(3) for t2 in texts[i:i + 2] for m in DOC_REF.finditer(t2)
                         if int(m.group(1)) == legislature and int(m.group(2)) == int(dossier)} - {number}
                if len(named) == 1:
                    return Found(same_as=named.pop(), evidence_anchor=blocks[i].anchor, label=label)
                raise NotFound("says its text is the same as another document's, without naming exactly one document of this dossier")
        raise NotFound("no first article, first division or address to the Chamber after the first page")
    start = _after_address(texts, start)
    # The text ends at the closing "Brussel, <date>" or where the annexes start: a bill's annexes follow the King's
    # signature and are outside its version, so they are left out here too.
    stop = next((i for i in range(start + 1, len(blocks)) if CLOSING.match(texts[i]) or ANNEX.match(flow(blocks[i].text))), None)
    if stop is not None:
        return _range(blocks, start, stop - 1, label)
    end = len(blocks) - 1
    while end > start and _trailing(blocks[end]):
        end -= 1
    return _range(blocks, start, end, label)


def _adopted_label(blocks, texts) -> str:
    """Which adoption this is, in the site's language, from the words printed on the first page ("Tekst aangenomen
    door de commissie voor ...", "... door de plenaire vergadering en aan de Koning ter bekrachtiging voorgelegd")."""
    for i, t in enumerate(texts):
        if blocks[i].page == 1 and t.startswith("tekst aangenomen"):  # the words are Dutch whatever language the block was given
            words = " ".join([t] + texts[i + 1:i + 4])
            where = "in plenary" if "plenaire vergadering" in t else "in committee" if "commissie" in words else ""
            if "tweede lezing" in t:
                where = f"{where} at second reading".strip()
            after = (", submitted for royal assent" if "bekrachtiging" in t else ", sent to the Senate" if "senaat" in t else "") if "plenary" in where else ""
            return f"Text adopted {where}{after}" if where else ""
    return ""


# ---------------------------------------------------------------- storing what was found


def rebuild_detected(dossier) -> tuple[int, list[tuple[str, str]]]:
    """Replace the dossier's detected versions by what the finder finds in its stored texts now. Returns (versions
    stored, [(document code, why none was found)]). A dossier with versions declared by an editor is left alone.
    Call inside a transaction."""
    from .bulktexts import version_documents
    from .models import TextBlock, TextStage

    if TextStage.objects.filter(dossier=dossier, origin="editor").exists():
        return 0, []
    TextStage.objects.filter(dossier=dossier).delete()
    found: list[tuple[object, Found]] = []
    problems: list[tuple[str, str]] = []
    for doc in version_documents(dossier):
        if not hasattr(doc, "text"):
            continue
        blocks = list(TextBlock.objects.filter(doc_text=doc.text, role="body").only("anchor", "page", "language", "text"))
        try:
            item = (find_in_main(blocks, doc.type_label) if doc.is_main
                    else find_in_adopted(blocks, dossier.legislature, dossier.number, doc.number))
        except NotFound as exc:
            problems.append((doc.code_raw, str(exc)))
            continue
        found.append((doc, item))
    made: dict[str, object] = {}
    for doc, item in found:  # in document order, so a document can only point back to an earlier one
        label = f"{item.label or ('Text as introduced' if doc.is_main else 'Adopted text')} (document {doc.number})"
        stage = TextStage(dossier=dossier, key=f"d{doc.number}", order=len(made), label=label, document=doc,
                          origin="detected", finder_version=FINDER_VERSION)
        if item.same_as:
            target = made.get(item.same_as)
            if target is None:
                problems.append((doc.code_raw, f"says its text is the same as document {item.same_as}, in which no version was found"))
                continue
            stage.same_as, stage.evidence_anchor = target, item.evidence_anchor
        else:
            stage.from_anchor, stage.to_anchor = item.from_anchor, item.to_anchor
        stage.save()
        made[doc.number] = stage
    return len(made), problems
