"""Find, without an editor, which blocks of a document are the bill's own text.

Works from the headings and closing formulas the Chamber prints in every document of a kind. It never guesses: a
document whose marks are not found gives no version, with the reason. What it finds is stored as a version marked
"detected", and shown as such.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .pdftext import flow

FINDER_VERSION = "stagefinder-0.3"  # 0.3: the heading of the tables of an accounts bill starts an annex

# Type label of the main document (as printed on the Dutch page) -> the heading that opens the bill's text inside it.
MAIN_KINDS = {
    "WETSVOORSTEL": ("law", {"wetsvoorstel", "proposition de loi", "voorstel van bijzondere wet", "proposition de loi spéciale"}),
    "WETSONTWERP": ("royal", {"wetsontwerp", "projet de loi", "ontwerp van bijzondere wet", "projet de loi spéciale"}),
    "VOORSTEL VAN RESOLUTIE": ("resolution", {"voorstel van resolutie", "proposition de résolution"}),
}
_FIRST = r"(?:1|i|1er|ier|één|een|eerste|premier|première|unique)"
START = re.compile(rf"^(?:(?:hoofdstuk|titel|afdeling|boek|deel|chapitre|titre|section|livre|partie)\s+{_FIRST}\b"
                   rf"|(?:artikel|article|art\.)\s*{_FIRST}\b|enig artikel\b)")
# The same marks inside a block, for a block that begins with the royal formula and runs on into the first article.
INNER_START = re.compile(rf"\b(?:(?:hoofdstuk|titel|chapitre|titre)\s+{_FIRST}\b|(?:artikel|article)\s+{_FIRST}\b|enig artikel\b)", re.IGNORECASE)
KING = re.compile(r"^(?:filip|philippe)\b", re.IGNORECASE)  # the royal formula: "FILIP, Koning der Belgen, ..."
# The end of the royal formula, when it is printed in a block of its own that runs on into the first article.
FORMULA_END = re.compile(r"(?:waarvan de tekst hierna volgt|dont la teneur suit|in te dienen)\s*:", re.IGNORECASE)
FORMULA_BLOCKS = 6  # the formula stands in the first blocks of a government bill's version, in each language
ADDRESS = {"de kamer van volksvertegenwoordigers", "la chambre des représentants"}  # opens the text of a resolution
_DAY = r"\d{1,2}(?:er)?\s+\w+\s+\d{4}"  # "6 oktober 2024", "1er mars 2026"
# "Gegeven te Brussel, 6 oktober 2024", "..., op 17 november 2025", "Donné à L'Île-d'Yeu, le 1er août 2026". The comma
# is required: "Assentiment est donné à l'Accord de coopération du 4 avril 2024" is an article, not the King's line.
GIVEN = re.compile(rf"\b(?:gegeven te|donné à)\s+[^,\d]{{2,30}},\s*(?:le |de |den |op )?{_DAY}", re.IGNORECASE)
# The King's line is also printed "Gedaan te Brussel, ..." / "Fait à Bruxelles, le ..." or as place and date alone; an
# article can hold the same words ("gedaan te Brussel op 29 maart 2023"), so these count only alone in a block and
# directly before the King's name ...
PLACE_DATE = re.compile(rf"^(?:(?:gedaan te|fait à)\s+)?[^,\d]{{2,30}},\s*(?:le\s+)?{_DAY}\.?$")
# ... or as a sentence of its own at the very end of the block that holds the last article (on the text as printed).
DONE_AT_END = re.compile(rf"(?<=[.;:”\"»]\s)(?:(?:Gedaan te|Fait à)\s+)?[A-ZÀ-Ý][^,.\d]{{1,30}},\s*(?:le\s+)?{_DAY}\.?$")
# ... or place, date and the King's name run into the last article: "... Brussel, 24 oktober 2025. FILIP Van Koningswege:"
DATE_AND_KING = re.compile(rf"\b[^\s,.\d][^,.\d]{{1,30}},\s*(?:le\s+)?{_DAY}\.?\s+(?:filip|philippe)\b.*$", re.IGNORECASE)
# Under a members' bill: the date, alone or with the signatures, run into the last article ("... op 1 januari 2027. 3 april
# 2026 Ann Example (cd&v) Bea Sample (MR)").
DATE_AND_NAMES = re.compile(rf"(?<=[.;:”\"»]\s){_DAY}(?:\s+(?:[^()]{{2,60}}\([^()]{{1,25}}\)\s*)+)?$")
CLOSING_WITHIN = 7  # the second language's closing line follows the first within this many blocks
TAIL_BLOCKS = 4  # the King's line stands in the last blocks of a government bill's version
# On the text as printed. A cooperation agreement a bill assents to is printed after the adopted text without the word, and
# the tables of a general accounts bill under a heading "TABELLEN" / "TABLEAUX" that stands alone in its block.
ANNEX = re.compile(r"^(?:BIJLAGEN?|ANNEXES?)\b|^(?:Bijlagen?|Annexes?)(?:\s+(?:\d+|[IVX]+)\b|\s+(?:bij|au|aux|à la)\b|\s*$)"
                   r"|^(?:Samenwerkingsakkoord tussen|Accord de coopération entre)\b|^(?:Gezien om gevoegd te worden|Vu pour être annexé)\b"
                   r"|^(?:TABELLEN|TABLEAUX)$")
# Printed on the cover of a document that holds only some articles of the bill (one committee's part of a programme
# law), or a bill the committee split off under its own title: neither is a version of the whole text.
PART = re.compile(r"\(\s*art\.?\s*\(?\s*(\d+)\s*(?:tot|à)\s*(\d+)")
SPLIT_OFF = re.compile(r"\bgesplitst(?:e)? wets(?:voorstel|ontwerp)\b|\b(?:proposition|projet) de loi scindée?\b")
PAGES = re.compile(r"\b(?:blz|pp?)\.\s*(\d+)(?:\s*(?:tot|à|-|–|en|et)\s*(\d+))?")
MAX_LANGUAGE_GAP = 0.2  # a version whose Dutch and French differ more than this in paragraphs was bounded wrongly
DOC_REF = re.compile(r"\bdoc\s+(\d{1,3})\s+(\d{3,4})/(\d{3})\b")
MAX_BLOCKS = 4000  # a version longer than this is tables and annexes, not text a reader compares
MAX_UNDETERMINED = 0.5
CLOSING = re.compile(r"^(?:brussel|bruxelles),?\s+(?:le\s+)?\d{1,2}\b")
SAME = re.compile(r"\b(?:is|zijn) dezelfde als\b|\bis identiek aan\b|\b(?:est|sont) identiques?\b")
_BROKEN_WORD = re.compile(r"(?<=[a-zé])-(?=[a-zé])")  # "de-zelfde", "iden-tique": a word hyphenated at a line end
SAME_WITHIN = 3  # the sentence, set in two columns, can be read as up to this many blocks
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
    pages: tuple = ()  # for a statement of identity: the pages of the other document it names, if any
    split: bool = False  # the cover says the committee split the bill: this document holds one of the resulting bills


def norm(text: str) -> str:
    return " ".join(flow(text).split()).casefold()


def own_text(text: str, main: bool, head: bool = True, tail: bool = True) -> str:
    """What of one block (on one line) of a detected version is the bill's text. The Chamber's PDFs sometimes run the
    royal formula into the first article and the last article into the King's closing line or into the date and
    signatures; a members' bill printed in two columns can leave the Dutch date before the French text. Empty when
    nothing of the block is bill text. head, tail: the block is among the first of a main document's version, where
    the formula can stand, or among the last, where the closing can."""
    if not main:
        return text
    if tail:
        cut = GIVEN.search(text) or DONE_AT_END.search(text) or DATE_AND_KING.search(text) or DATE_AND_NAMES.search(text)
        if cut:
            text = text[:cut.start()].rstrip()
    if head:
        formula = FORMULA_END.search(text)
        if formula or KING.match(text):
            inner = INNER_START.search(text, formula.end() if formula else 0)
            text = text[inner.start():] if inner else ""
    if _DATE.match(text.casefold()):
        return ""
    return text


def _trailing(block) -> bool:
    text = norm(block.text)
    if _DATE.match(text) or _SIGNED.match(text):
        return True
    return block.language == "und" and len(text) <= 60 and not text.endswith((".", ";", ":", ","))  # a page or note number, a name; not a sentence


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


def _with_twin(blocks, texts, start: int, floor: int) -> int:
    """The block before the start when it is the other language's opening that the start pattern missed (a misprinted
    "HOOFSTUK 1", a heading run into the article)."""
    if start > floor and blocks[start - 1].language != blocks[start].language and INNER_START.search(texts[start - 1][:120]) \
            and not KING.match(texts[start - 1]) and not FORMULA_END.search(texts[start - 1]):
        return start - 1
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
        def closes(i):  # the King's line, in any of its printed forms
            printed = flow(blocks[i].text)
            return bool(GIVEN.search(printed) or DATE_AND_KING.search(printed)) or (
                bool(PLACE_DATE.match(texts[i]) or DONE_AT_END.search(printed)) and any(KING.match(t) for t in texts[i + 1:i + 4]))

        def alone(i):  # ... in a block of its own
            return bool(GIVEN.match(texts[i]) or PLACE_DATE.match(texts[i]))

        given = next((i for i in range(at[0] + 1, len(blocks)) if closes(i)), None)
        if given is None:
            raise NotFound("no 'Gegeven te' line after the heading")
        first = max(i for i in at if i < given) + 1
        while first < given and texts[first] in headings:
            first += 1
        # The line is printed once per language, each alone or run together with the last article (own_text() cuts it
        # there); the second language's last article can stand between the two lines. The King's name ends the search.
        end = given
        for i in range(given + 1, min(given + CLOSING_WITHIN, len(blocks))):
            if KING.match(texts[i]):
                break
            if closes(i):
                end = i
        while end >= first and alone(end):
            end -= 1
        start = next((i for i in range(first, end + 1) if START.match(texts[i]) or (
            i < first + 2 * FORMULA_BLOCKS and own_text(flow(blocks[i].text), True))  # the formula running on into the first article
            and (KING.match(texts[i]) or FORMULA_END.search(texts[i]))), None)
        if start is None:
            raise NotFound("no first article between the heading and the 'Gegeven te' line")
        start = _with_twin(blocks, texts, start, first)
        annex = next((i for i in range(start + 1, end + 1) if ANNEX.match(flow(blocks[i].text))), None)
        return _range(blocks, start, end if annex is None else annex - 1)  # annexes before the King's line, as in a programme law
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
    cover = [_undoubled(t) for i, t in enumerate(texts) if blocks[i].page == 1]
    part = next((m for t in cover for m in [PART.search(t)] if m), None)
    if part:
        raise NotFound(f"holds only articles {part.group(1)} to {part.group(2)} of the bill")
    split = any(SPLIT_OFF.search(t) for t in cover)
    label = _adopted_label(cover)
    start = next((i for i, t in enumerate(texts) if blocks[i].page > 1 and (START.match(t) or t.rstrip(",") in ADDRESS)), None)
    if start is None:
        whole = [_BROKEN_WORD.sub("", t) for t in texts]
        for i, t in enumerate(whole):
            if SAME.search(t):
                # The sentence may run on into the next blocks (two language columns read as one), up to the closing line.
                sentence = whole[i:i + SAME_WITHIN]
                sentence = sentence[:next((k for k, t2 in enumerate(sentence) if k and CLOSING.match(t2)), len(sentence))]
                named = {m.group(3) for t2 in sentence for m in DOC_REF.finditer(t2)
                         if int(m.group(1)) == legislature and int(m.group(2)) == int(dossier)} - {number}
                if len(named) == 1:
                    pages = next((m for t2 in sentence for m in [PAGES.search(t2)] if m), None)
                    return Found(same_as=named.pop(), evidence_anchor=blocks[i].anchor, label=label, split=split,
                                 pages=(int(pages.group(1)), int(pages.group(2) or pages.group(1))) if pages else ())
                raise NotFound("says its text is the same as another document's, without naming exactly one document of this dossier")
        raise NotFound("no first article, first division or address to the Chamber after the first page")
    start = _with_twin(blocks, texts, _after_address(texts, start), next(i for i, b in enumerate(blocks) if b.page > 1))
    # The text ends at the closing "Brussel, <date>" or where the annexes start: a bill's annexes follow the King's
    # signature and are outside its version, so they are left out here too.
    stop = next((i for i in range(start + 1, len(blocks)) if CLOSING.match(texts[i]) or ANNEX.match(flow(blocks[i].text))), None)
    end = len(blocks) - 1
    if stop is not None:
        end = stop - 1
    else:
        while end > start and _trailing(blocks[end]):
            end -= 1
    return replace(_range(blocks, start, end, label), split=split)


def _undoubled(text: str) -> str:
    """A line the PDF sets in imitation bold comes out with every letter twice ("ddoooorr ddee ccoommmmiissssiiee")."""
    return re.sub(r"\b(?:(\w)\1)+\b", lambda m: m.group(0)[::2], text) if re.search(r"\b(?:(\w)\1){3,}\b", text) else text


def _adopted_label(cover) -> str:
    """Which adoption this is, in the site's language, from the words printed on the first page ("Tekst aangenomen
    door de commissie voor ...", "Artikelen aangenomen in eerste lezing", "... door de plenaire vergadering en aan de
    Koning ter bekrachtiging voorgelegd"). cover: the first page's blocks, normalised; the words may be spread over
    several of them, with the French ones in between."""
    at = next((i for i, t in enumerate(cover) if re.match(r"(?:tekst|artikelen) aangenomen\b", t)), None)
    if at is None:
        return ""
    # ... up to the list of the dossier's documents ("Zie: Doc 56 0743/ (2024/2025): 001: ...", "Stukken: Doc 56 ..."),
    # which names earlier adoptions.
    stop = next((i for i in range(at, len(cover)) if cover[i].startswith(("zie", "voir")) or re.search(r"\bdoc\s+\d{2}\b", cover[i])
                 or SAME.search(cover[i])), len(cover))
    words = " ".join(cover[at:stop])
    what = "Articles adopted" if cover[at].startswith("artikelen") else "Text adopted"
    where = " in plenary" if "plenaire vergadering" in words else " in committee" if "commissie" in words else ""
    reading = " at first reading" if "eerste lezing" in words else " at second reading" if "tweede lezing" in words else ""
    after = (", submitted for royal assent" if "bekrachtiging" in words else ", sent to the Senate" if "senaat" in words else "") if where == " in plenary" else ""
    return f"{what}{where}{reading}{after}" if where or reading else ""


TYPE_NAMES = (("ARTIKELEN BIJ 1E STEMMING", "Articles adopted at first reading"), ("ARTIKELEN IN 2E LEZING", "Articles adopted at second reading"),
              ("ARTIKELEN AANGENOMEN IN PLENAIRE", "Articles adopted in plenary"))  # by the document's kind, when the cover cannot be read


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
    continued = ""  # the first document with a bill split by the committee: taken as the one that continues this bill
    for doc, item in found:  # in document order, so a document can only point back to an earlier one
        by_kind = next((name for kind, name in TYPE_NAMES if doc.type_label.upper().startswith(kind)), "Adopted text")
        label = f"{item.label or ('Text as introduced' if doc.is_main else by_kind)} (document {doc.number})"
        stage = TextStage(dossier=dossier, key=f"d{doc.number}", order=len(made), label=label, document=doc,
                          origin="detected", finder_version=FINDER_VERSION)
        if item.same_as:
            target = made.get(item.same_as)
            if target is None:
                problems.append((doc.code_raw, f"says its text is the same as document {item.same_as}, in which no version was found"))
                continue
            if item.pages and not _covers(item.pages, target.source()):
                problems.append((doc.code_raw, f"says its text is the same as pages {item.pages[0]} to {item.pages[1]} of document {item.same_as}, only a part of that text"))
                continue
            stage.same_as, stage.evidence_anchor = target, item.evidence_anchor
        else:
            if item.split and continued:
                problems.append((doc.code_raw, f"a bill split off by the committee; document {continued} is taken as the one that continues this bill"))
                continue
            continued = doc.number if item.split else continued
            stage.from_anchor, stage.to_anchor = item.from_anchor, item.to_anchor
            sizes = [len(stage.paragraphs(language)) for language in ("nl", "fr")]
            if min(sizes) and max(sizes) - min(sizes) > max(3, MAX_LANGUAGE_GAP * max(sizes)):
                problems.append((doc.code_raw, f"the Dutch and French texts found differ too much in length ({sizes[0]} and {sizes[1]} paragraphs)"))
                continue
        stage.save()
        made[doc.number] = stage
    return len(made), problems


def _covers(pages: tuple, stage) -> bool:
    """Whether the pages a statement names hold the whole of that stage's text (they may hold more: annexes)."""
    from .models import TextBlock

    held = dict(TextBlock.objects.filter(doc_text=stage.document.text, anchor__in=[stage.from_anchor, stage.to_anchor]).values_list("anchor", "page"))
    return pages[0] <= held[stage.from_anchor] and held[stage.to_anchor] <= pages[1]
