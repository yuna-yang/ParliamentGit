"""Find, without an editor, which blocks of a document are the bill's own text.

Works from the headings and closing formulas the Chamber prints in every document of a kind. It never guesses: a
document whose marks are not found gives no version, with the reason. What it finds is stored as a version marked
"detected", and shown as such.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .pdftext import flow

FINDER_VERSION = "stagefinder-0.7"
# 0.5: proposals to change the Rules, to set up an inquiry or to revise the Constitution, budgets, bills sent by
# the Senate, the base text in a report; a heading TABEL / TABLEAU starts an annex; every refusal has a code.
# 0.4: a cooperation agreement and the tables of an accounts bill end the text, the promulgation formula and a closing line
# without a comma stand outside it, a document with one part of a bill keeps its bounds, two bills in one document.
# 0.3: the heading of the tables of an accounts bill starts an annex.

# Type label of the main document (as printed on the Dutch page) -> the heading that opens the bill's text inside it.
_BILL_HEADINGS = {"wetsontwerp", "projet de loi", "ontwerp van bijzondere wet", "projet de loi spéciale"}
_PROPOSAL_HEADINGS = {"voorstel", "proposition"}
_REVISION_HEADINGS = {"voorstel van verklaring", "proposition de déclaration", "voorstel tot herziening", "proposition de révision",
                      "voorstel tot herziening van de grondwet", "proposition de révision de la constitution"}
MAIN_KINDS = {
    "WETSVOORSTEL": ("law", {"wetsvoorstel", "proposition de loi", "voorstel van bijzondere wet", "proposition de loi spéciale"}),
    "WETSONTWERP": ("royal", _BILL_HEADINGS),
    "BEGROTING": ("royal", _BILL_HEADINGS),
    "VOORSTEL VAN RESOLUTIE": ("resolution", {"voorstel van resolutie", "proposition de résolution"}),
    "VOORSTEL REGLEMENT": ("law", _PROPOSAL_HEADINGS),
    "VOORSTEL ONDERZOEKSCOMMISSIE": ("law", _PROPOSAL_HEADINGS),
    "VOORSTEL TOT HERZIENING": ("law", _PROPOSAL_HEADINGS | _REVISION_HEADINGS),
    "OVERGEZONDEN ONTWERP": ("sent", set()),  # a bill the Senate sent: printed like an adopted text, without a heading behind the cover
    "VERSLAG": ("report", {"basistekst voor de bespreking", "texte de base pour la discussion"}),  # a report that opens a dossier
}
_FIRST = r"(?:1|i|1er|ier|één|een|eerste|premier|première|unique)"
START = re.compile(rf"^(?:(?:hoofdstuk|titel|afdeling|boek|deel|chapitre|titre|section|livre|partie)\s+{_FIRST}\b"
                   rf"|(?:artikel|article|art\.)\s*{_FIRST}\b|enig artikel\b)")
# The same marks inside a block, for a block that begins with the royal formula and runs on into the first article.
INNER_START = re.compile(rf"\b(?:(?:hoofdstuk|titel|chapitre|titre)\s+{_FIRST}\b|(?:artikel|article)\s+{_FIRST}\b|enig artikel\b)", re.IGNORECASE)
# The other language's first heading with a letter wrong or missing ("HOOFSTUK 1"), told by its form alone: a word in capitals and
# the number one. It counts only directly before the start.
MISPRINTED_START = re.compile(rf"^[A-ZÀ-Ý]{{4,}}\s+(?i:{_FIRST})\.?$")
# "Kondigen deze wet af, bevelen dat ...", "Promulguons la présente loi, ...": words of the King, printed before his closing line.
PROMULGATION = re.compile(r"^(?:kondigen (?:deze wet|dit) af\b|promulguons la présente\b)")
KING = re.compile(r"^(?:filip|philippe)\b", re.IGNORECASE)  # the royal formula: "FILIP, Koning der Belgen, ..."
# The end of the royal formula, when it is printed in a block of its own that runs on into the first article.
FORMULA_END = re.compile(r"(?:waarvan de tekst hierna volgt|dont la teneur suit|in te dienen)\s*:", re.IGNORECASE)
FORMULA_BLOCKS = 6  # the formula stands in the first blocks of a government bill's version, in each language
ADDRESS = {"de kamer van volksvertegenwoordigers", "la chambre des représentants"}  # opens the text of a resolution
_DAY = r"\d{1,2}(?:er)?\s+\w+\s+\d{4}"  # "6 oktober 2024", "1er mars 2026"
# "Gegeven te Brussel, 6 oktober 2024", "..., op 17 november 2025", "Donné à L'Île-d'Yeu, le 1er août 2026". The comma
# is required: "Assentiment est donné à l'Accord de coopération du 4 avril 2024" is an article, not the King's line.
GIVEN = re.compile(rf"\b(?:gegeven te|donné à)\s+[^,\d]{{2,30}},\s*(?:le |de |den |op )?{_DAY}", re.IGNORECASE)
# Without the comma, or with a year that misses a digit, only where the line has the block to itself and the place is one word:
# "donné à l'accord de coopération du 4 avril 2024." is the end of an article cut by a page.
GIVEN_ALONE = re.compile(r"^(?:gegeven te|donné à)\s+[^,\d\s]{2,30},?\s+(?:le |de |den |op )?\d{1,2}(?:er)?\s+\w+\s+\d{2,4}[.,]?$")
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
# An agreement's name directly under a division heading is the title of that division, not the agreement itself.
AGREEMENT = re.compile(r"^(?:samenwerkingsakkoord|accord de coop[eé]ration)\b")
DIVISION_ALONE = re.compile(r"^(?:hoofdstuk|titel|afdeling|boek|deel|chapitre|titre|section|livre|partie)\s+(?:\d+|[ivxl]+)(?:er|re)?\.?$")
PROMULGATION_BLOCKS = 6  # the formula in both languages, each perhaps cut by a page
CLOSING_WITHIN = 7  # the second language's closing line follows the first within this many blocks
BEHIND_MIN = 30  # characters: a shorter paragraph behind the closing line ("Art. 2", "2024", "VERDRAG") is printed anywhere, and
BEHIND_WITHIN = 4  # counts only when a longer one follows in the text as it does there, within this many blocks
TAIL_BLOCKS = 4  # the King's line stands in the last blocks of a government bill's version
# On the text as printed. A cooperation agreement a bill assents to is printed after the adopted text without the word, and
# the tables of a general accounts bill under a heading "TABELLEN" / "TABLEAUX" that stands alone in its block. Those of a
# budget open with "TABEL 1", "TABEL GEVOEGD BIJ DE WET" or "TABEL VAN DE VOORLOPIGE KREDIETEN PER PROGRAMMA".
ANNEX = re.compile(r"^(?:BIJLAGEN?|ANNEXES?)\b|^(?:Bijlagen?|Annexes?)(?:\s+(?:\d+|[IVX]+)\b|\s+(?:bij|au|aux|à la)\b|\s*$)"
                   r"|^(?:Samenwerkingsakkoord tussen|Accord de coopération entre)\b|^(?:Gezien om gevoegd te worden|Vu pour être annexé)\b"
                   r"|^SAMENWERKINGSAKKOORD(?:\s+ACCORD DE COOP[EÉ]RATION)?$|^ACCORD DE COOP[EÉ]RATION$"
                   rf"|^(?:Samenwerkingsakkoord van (?:de )?{_DAY} tussen|Accord de coopération du {_DAY} entre)\b")
TABLES = re.compile(r"^(?:TABEL|TABLEAU)\b|^(?:TABELLEN|TABLEAUX)(?:\s[^a-zà-ÿ]*)?$")  # the plural in a line of capitals only
# A part's heading with nothing between it and the heading of an annex ("EERSTE DEEL", "TABEL GEVOEGD BIJ DE WET") is the annex's.
PART_ALONE = re.compile(r"^(?:eerste|tweede|derde|vierde) deel$|^(?:première|premiere|deuxième|seconde|troisième|quatrième) partie$|^(?:deel|partie) (?:\d+|[ivx]+)$")
ARTICLE_NUMBER = re.compile(r"^(?:artikel|article|art\.)\s*(\d+)(?:er)?\b(?![./]\d)")
# A numbered section of a report ("II. — ALGEMENE BESPREKING", "II. — Algemene bespreking"). A text can number its own points "II. – de Staten ...;":
# those go on in small letters or end with a mark.
REPORT_SECTION = re.compile(r"^([IVX]+)\s*\.\s*[—–-]\s*[A-ZÀ-Ý][^.;:]{2,200}(?<![,\s])$")
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII")
# Printed on the cover of a document that holds only some articles of the bill (one committee's part of a programme
# law), or a bill the committee split off under its own title: neither is a version of the whole text.
PART = re.compile(r"\(\s*art\.?\s*\(?\s*(\d+\s*(?:tot|à)\s*\d+(?:\s*(?:,|\ben\b|\bet\b)\s*\d+(?:\s*(?:tot|à)\s*\d+)?)*)")  # also "(art. 71 tot 74 en 130 tot 133)"
# ... and the first heading of such a part: a division or an article of any number.
PART_START = re.compile(r"^(?:(?:hoofdstuk|titel|afdeling|boek|deel|chapitre|titre|section|livre|partie)\s+(?:\d+|[ivxl]+)(?:er)?\b|(?:artikel|article|art\.)\s*\d+\b)")
# Two bills in one document, "WETSONTWERP (I)" and "WETSONTWERP (II)": the heading's number.
NUMBERED = re.compile(r"^(.+?)\s*\(([ivx]+|\d+)\)$")
TITLE_WORDS = 4  # different words; fewer ("van de wet") stand under any heading
SPLIT_OFF = re.compile(r"\bgesplitst(?:e)? wets(?:voorstel|ontwerp)\b|\b(?:proposition|projet) de loi scindée?\b")
PAGES = re.compile(r"\b(?:blz|pp?)\.\s*(\d+)(?:\s*(?:tot|à|-|–|en|et)\s*(\d+))?")
MAX_LANGUAGE_GAP = 0.2  # a version whose Dutch and French differ more than this in paragraphs was bounded wrongly
DOC_REF = re.compile(r"\bdoc\s+(\d{1,3})\s+(\d{3,4})/(\d{3})\b")
MAX_BLOCKS = 4000  # a version longer than this is tables and annexes, not text a reader compares ...
MAX_UNDETERMINED_LONG = 0.1  # ... unless nearly all of it has a language: such tables have none in half their blocks, a long bill in 2 of 1,000
MAX_UNDETERMINED = 0.5
CLOSING = re.compile(r"^(?:brussel|bruxelles),?\s+(?:le\s+)?\d{1,2}\b")
SAME = re.compile(r"\b(?:is|zijn) dezelfde als\b|\bis identiek aan\b|\b(?:est|sont) identiques?\b")
_BROKEN_WORD = re.compile(r"(?<=[a-zé])-(?=[a-zé])")  # "de-zelfde", "iden-tique": a word hyphenated at a line end
SAME_WITHIN = 3  # the sentence, set in two columns, can be read as up to this many blocks
_DATE = re.compile(r"^(?:le )?\d{1,2}(?:er)?\s+\w+\s+\d{4}[.,]?$")
_SIGNED = re.compile(r"^(?:[^()\s][^()]{1,59}\([^()]{1,25}\)+\s*)+$")  # "Els Van Hoof (cd&v) Nathalie Muylle (cd&v)"
# One signer on a line of its own, with a bracket missing or a stray mark behind it: "Sammy Mahdi (cd&v", "Dieter Vanbesien Ecolo-Groen)", "Nawal Farih (cd&v)#"
_SIGNER = re.compile(r"^(?=[^()]*[()])[A-ZÀ-Ý][^()\d.;:]{2,59}\(?[^()\d.;:]{1,25}\)?#?$")
# A name of two words or more, each with a capital but for particles ("Kjell Vander Elst", "Koen Van den Heuvel (cd&v", "Jan de Wit*")
_PERSON = re.compile(r"^(?!(?i:art|artikel|article|hoofdstuk|chapitre|titel|titre|afdeling|onderafdeling|section|sous-section|boek|livre|deel|partie|bijlagen?|annexes?|tabel|tableau|koninklijk|arrêté|besluit|wet|loi)\b)[A-ZÀ-Ý][^\W\d_]*[\w’'.-]*(?:\s+(?:van|de|den|der|du|la|le|el|ter|ten|te|d’|[A-ZÀ-Ý][\w’'-]*\.?)){1,6}"
                     r"(?:\s+\(?[^()\d.;:]{1,25}\)?)?\s*[#*,]?$")
SEARCH_AFTER_HEADING = 12  # a law proposed by members starts right after its heading
SIGNED_WITHIN = 3  # the signatures follow the date under a members' bill within this many blocks


# What kind of refusal it is, for a program that counts them; the message is for a reader.
REFUSALS = {
    "not-found": "a mark that bounds the text is missing, or what stands between the marks is no text to compare",
    "no-text-heading": "a main document of a kind, or a report, in which no heading is known that opens a text",
    "ambiguous-pointer": "says its text is another document's without naming exactly one of the dossier",
    "partial-pointer": "holds only some articles of the bill and prints none of them",
}


class NotFound(Exception):
    """The marks that bound the bill's text were not found; the message says which, the code (REFUSALS) what kind of refusal it is."""

    def __init__(self, message: str, code: str = "not-found"):
        if code not in REFUSALS:
            raise ValueError(f"unknown refusal code {code!r}")
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Found:
    from_anchor: str = ""
    to_anchor: str = ""
    same_as: str = ""  # document number this document says its text is the same as
    evidence_anchor: str = ""
    label: str = ""
    pages: tuple = ()  # for a statement of identity: the pages of the other document it names, if any
    part: str = ""  # "articles 65 to 74": the cover says the document holds only these articles of the bill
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


def _signatures(block) -> bool:
    """Whether a block right under a date holds the names under a members' bill. Where one of several lines is misprinted, the others say so."""
    if _SIGNED.match(norm(block.text)):
        return True
    lines = [line.strip() for line in block.text.strip().split("\n")]
    return all(_SIGNER.match(line) for line in lines) and any(_SIGNED.match(line.rstrip("#")) for line in lines)


def _names(block) -> bool:
    """Whether every line of a block is the name of a person, with or without a party. Such lines are signatures only under a date
    printed in both languages: a name alone can be a heading or a line of a table."""
    return all(_PERSON.match(line.strip()) for line in block.text.strip().split("\n"))


def _closes_page(blocks, i: int) -> bool:
    """Whether nothing but names and page or note numbers follows this block on its page. Names without a party close a text only there."""
    behind = next((b for b in blocks[i + 1:] if not (_names(b) or _trailing(b))), None)
    return behind is None or behind.page != blocks[i].page


def _dates(block) -> int:
    """How many dates a block holds, when it holds nothing else: "22 juillet 2024" and "22 juli 2024" can be one block."""
    lines = [" ".join(line.split()).casefold() for line in block.text.strip().split("\n")]
    return len(lines) if all(_DATE.match(line) for line in lines) else int(_DATE.match(norm(block.text)) is not None)


def own_blocks(blocks, main: bool, language: str) -> list[tuple]:
    """(block, its bill text on one line) for the blocks of a detected version, from its first to its last, in one language. A block whose
    language could not be determined (a centred "Art. 3", a number) belongs to every language. What is no bill text is
    left out: the dating line of one language can stand before the last paragraph of the other (56K0272001)."""
    mine = [block for block in blocks if block.language in (language, "und")]
    last = len(mine) - TAIL_BLOCKS
    own = [(block, own_text(flow(block.text), main, i < FORMULA_BLOCKS, i >= last)) for i, block in enumerate(mine)]
    return [(block, text) for block, text in own if text]


def _trailing(block) -> bool:
    text = norm(block.text)
    if _DATE.match(text) or _SIGNED.match(text):
        return True
    return block.language == "und" and len(text) <= 60 and not text.endswith((".", ";", ":", ","))  # a page or note number, a name; not a sentence


def _signed_date(blocks, texts, start: int) -> int | None:
    """The block at which the members' text that opens here is closed: the date with signatures under it. The Dutch date can
    stand before the last French paragraph; then the text is closed by what follows that paragraph."""
    for i in range(start + 1, len(texts)):
        if _dates(blocks[i]):
            under = range(i + 1, min(i + 1 + SIGNED_WITHIN, len(texts)))
            twice = _dates(blocks[i]) > 1 or any(_dates(blocks[k]) for k in under)  # the date in both languages
            signed = next((k for k in under if _signatures(blocks[k]) or twice and _names(blocks[k]) and _closes_page(blocks, k) and not _goes_on(texts, start, k)), None)
            if signed is not None:
                return next((k + 1 for k in range(signed - 1, i, -1) if not _trailing(blocks[k])), i)
    return None


_POINT = re.compile(r"^(\d{1,3})(?:\.\d{1,2})*\s*\.?\s+\D")  # "3. verzoekt", "3.1. verzoekt": a request of a resolution
_LETTER = re.compile(r"^([a-z]{1,3})\s*\.\s*\w")  # "C. gelet op", in lower case as norm() gives it


def _goes_on(texts, start: int, i: int) -> bool:
    """Whether the numbering of the text that opens at start goes on behind block i: its articles, or the recitals and requests
    of a resolution. Then a heading or a name at block i stands inside the text and does not end it."""
    def letter(match) -> int:
        said = match.group(1)
        return (len(said) - 1) * 26 + ord(said[0]) - 96 if len(set(said)) == 1 else 0

    for pattern, number in ((ARTICLE_NUMBER, lambda m: int(m.group(1))), (_LETTER, letter), (_POINT, lambda m: int(m.group(1)))):
        printed = [number(m) for t in texts[start:i] if (m := pattern.match(t))]
        run = 0
        for n in printed:
            run += n == run + 1
        behind = next((number(m) for t in texts[i:] if (m := pattern.match(t))), 0)
        # The same number again is the other language's; "Article 1" behind a text of one article opens another text.
        if printed and behind > 1 and any(behind in (n, n + 1) for n in (printed[-1], run)):
            return True
        if run and pattern is ARTICLE_NUMBER:  # the points of an article are numbered anew in each
            return False
    return False


def _second_text(blocks, texts, start: int, headings, family: str, signed: int | None) -> int | None:
    """The block behind a members' text, on a later page, that opens a page with the heading of another text or of an annex. With
    signatures read behind it (signed), an annex may belong to the text: then it counts only when a text of its own opens under it."""
    for i in range(start + 1, len(blocks)):
        if blocks[start].page < blocks[i].page != blocks[i - 1].page and (
                texts[i] in headings or _opens_annex(blocks, texts, i) and (signed is None or _opens_text(texts, i, family))) and not _goes_on(texts, start, i):
            return i
    return None


def _end_of_members_text(blocks, texts, start: int, before: int | None) -> int:
    """The last block before the date and signatures that close a members' bill; what follows them (notes) is left out.
    before: where a second text opens, or the signatures already found."""
    signed = _signed_date(blocks, texts, start)
    end = min(i for i in (signed, before, len(blocks)) if i is not None and i > start) - 1
    while end > start and _trailing(blocks[end]):
        end -= 1
    return end


def _range(blocks, start: int, end: int, label: str = "") -> Found:
    if end < start:
        raise NotFound("the text between the opening and closing marks is empty")
    size = end - start + 1
    undetermined = sum(1 for b in blocks[start:end + 1] if b.language == "und")
    if size > MAX_BLOCKS and undetermined > MAX_UNDETERMINED_LONG * size:
        raise NotFound(f"the text runs over {size} blocks (tables or annexes); too long to compare")
    if undetermined > MAX_UNDETERMINED * size:
        raise NotFound("most of the text is tables or figures without a determinable language")
    return Found(from_anchor=blocks[start].anchor, to_anchor=blocks[end].anchor, label=label)


def _after_address(texts, start: int) -> int:
    """The address "De Kamer van volksvertegenwoordigers," is a fixed formula, printed once per language; the text follows."""
    while start < len(texts) and texts[start].rstrip(",") in ADDRESS:
        start += 1
    return start


def _opens_annex(blocks, texts, i: int) -> bool:
    if TABLES.match(flow(blocks[i].text)):
        # Not a table that an article puts into another act: there the bill's next article follows.
        numbers = [int(m.group(1)) for t in texts[:i] if (m := ARTICLE_NUMBER.match(t))]
        return not numbers or not any((m := ARTICLE_NUMBER.match(t)) and int(m.group(1)) == numbers[-1] + 1 for t in texts[i + 1:])
    return bool(ANNEX.match(flow(blocks[i].text))) and not (AGREEMENT.match(texts[i]) and any(DIVISION_ALONE.match(t) for t in texts[max(0, i - 3):i]))


def _part_held(printed: str) -> str:
    """ "71 tot 74 en 130 tot 133" -> "articles 71 to 74 and 130 to 133"."""
    return "articles " + re.sub(r"\s*,\s*", ", ", re.sub(r"\s*\b(?:en|et)\b\s*", " and ", re.sub(r"\s*(?:tot|à)\s*", " to ", printed)))


def _with_twin(blocks, texts, start: int, floor: int) -> int:
    """The block before the start when it is the other language's opening that the start pattern missed (a misprinted
    "HOOFSTUK 1", a heading run into the article)."""
    if start > floor and blocks[start - 1].language != blocks[start].language and INNER_START.search(texts[start - 1][:120]) \
            and not KING.match(texts[start - 1]) and not FORMULA_END.search(texts[start - 1]):
        return start - 1
    if start > floor and blocks[start - 1].language != blocks[start].language and MISPRINTED_START.match(flow(blocks[start - 1].text).strip()):
        return start - 1
    return start


def _opens_text(texts, heading: int, family: str) -> bool:
    """Whether a first article or division, or for a resolution the address to the Chamber, stands right below this heading."""
    below = texts[heading + 1:heading + 1 + SEARCH_AFTER_HEADING]
    return any(START.match(t) if family == "law" else t.rstrip(",") in ADDRESS for t in below)


def _bill_number(texts, blocks, headings, title: str) -> str:
    """Which of the bills that share one document has this title: the number behind the heading ("i", "ii") under which the first
    page prints the title's words. "" when the page numbers no heading; NotFound when the title fits none or several."""
    under: dict[str, set] = {}
    number = ""
    for i, text in enumerate(texts):
        if blocks[i].page > 1 or text.startswith(("zie", "voir")):
            break
        named = NUMBERED.match(text)
        if named and named.group(1) in headings:
            number = named.group(2)
            under.setdefault(number, set())
        elif number:
            under[number] |= set(re.findall(r"\w+", text))
    if not under:
        return ""
    words = set(re.findall(r"\w+", norm(title))) - headings
    fits = [number for number, printed in under.items() if len(words) >= TITLE_WORDS and words <= printed]
    if len(fits) != 1:
        raise NotFound(f"the document holds {len(under)} bills, and the dossier's title fits {'none' if not fits else 'several'} of them")
    return fits[0]


def find_in_main(blocks, type_label: str, title: str = "") -> Found:
    """blocks: the document's body blocks in reading order (objects with anchor, page, language, text). title: the
    dossier's, to tell which bill is meant when the document holds several."""
    kind = next((v for k, v in MAIN_KINDS.items() if type_label.upper().startswith(k)), None)
    if kind is None:
        raise NotFound(f"main documents of the kind {type_label!r} are not handled", "no-text-heading")
    family, headings = kind
    texts = [norm(b.text) for b in blocks]
    if family == "sent":
        start = _first_opening(blocks, texts, START)
        if start is None:
            raise NotFound("no first article, first division or address to the Chamber after the first page")
        return _text_without_closing_formula(blocks, texts, start, "Text sent by the Senate")
    if family == "report":
        return _base_text(blocks, texts, headings)
    at = [i for i, t in enumerate(texts) if t in headings and blocks[i].page > 1]
    if not at and (number := _bill_number(texts, blocks, headings, title)):
        numbered = {i: m.group(2) for i, t in enumerate(texts) if (m := NUMBERED.match(t)) and m.group(1) in headings and blocks[i].page > 1}
        headings = {f"{heading} ({number})" for heading in headings}
        # Not the lines of a table of contents: the King's name follows before the heading of another bill.
        at = [i for i, n in numbered.items() if n == number and (king := next((k for k in range(i + 1, min(i + 1 + 2 * FORMULA_BLOCKS, len(blocks))) if KING.match(texts[k])), None))
              and all(numbered.get(k, number) == number for k in range(i, king))]
    if not at:
        raise NotFound(f"no heading {sorted(headings)[-1].upper()!r} after the first page")
    if family == "royal":
        # Between the heading and the King's "Gegeven te ..." stand the royal formula and then the articles. The words
        # of the heading are printed again further on (tables of coordinated texts), so take the heading before the line.
        def closes(i):  # the King's line, in any of its printed forms
            printed = flow(blocks[i].text)
            return bool(GIVEN.search(printed) or GIVEN_ALONE.match(texts[i]) or DATE_AND_KING.search(printed)) or (
                bool(PLACE_DATE.match(texts[i]) or DONE_AT_END.search(printed)) and any(KING.match(t) for t in texts[i + 1:i + 4]))

        def alone(i):  # ... in a block of its own
            return bool(GIVEN.match(texts[i]) or GIVEN_ALONE.match(texts[i]) or PLACE_DATE.match(texts[i]))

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
        # The formula stands in both languages, and a page can cut it.
        end = next((i for i in range(max(first, end - PROMULGATION_BLOCKS + 1), end + 1) if PROMULGATION.match(texts[i])), end + 1) - 1
        start = next((i for i in range(first, end + 1) if START.match(texts[i]) or (
            i < first + 2 * FORMULA_BLOCKS and own_text(flow(blocks[i].text), True))  # the formula running on into the first article
            and (KING.match(texts[i]) or FORMULA_END.search(texts[i]))), None)
        if start is None:
            raise NotFound("no first article between the heading and the 'Gegeven te' line")
        start = _with_part_heading(texts, _with_twin(blocks, texts, start, first), first - 1)
        annex = next((i for i in range(start + 1, end + 1) if _opens_annex(blocks, texts, i)), None)
        return _range(blocks, start, end if annex is None else _with_part_heading(texts, annex, start) - 1)  # annexes before the King's line, as in a programme law
    # The heading can be printed above the explanatory text too, so the last one counts; but one behind the date and signatures
    # opens a second text (56K1634001: the proposal, then the new regulation it annexes to the Rules).
    opening = next((i for i in at if _opens_text(texts, i, family)), at[-1])
    signed = _signed_date(blocks, texts, opening)
    # The signatures may not have been read, or only those of a second text behind this one: then its heading, at the top of a page, ends this one.
    signed = min((i for i in (signed, _second_text(blocks, texts, opening, headings, family, signed)) if i is not None), default=None)
    first = max(i for i in at if signed is None or i < signed)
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
    return _range(blocks, start, _end_of_members_text(blocks, texts, start, signed))


def _base_text(blocks, texts, headings) -> Found:
    """The text a committee discussed and printed in its report, in a dossier that opens with that report: from behind the address
    to the Chamber under "Basistekst voor de bespreking" to the report's next section. The heading, the title and the
    address can stand in one block."""
    at = next((i for i, t in enumerate(texts) if blocks[i].page > 1 and any(t.startswith(h) for h in headings)), None)
    if at is None:
        raise NotFound("a report that prints no text under 'Basistekst voor de bespreking'", "no-text-heading")
    start = next((i for i in range(at, min(at + SEARCH_AFTER_HEADING, len(blocks))) if any(texts[i].rstrip(",").endswith(a) for a in ADDRESS)), None)
    if start is None:
        raise NotFound("no address to the Chamber under the heading of the base text")
    while start < len(texts) and any(texts[start].rstrip(",").endswith(a) for a in ADDRESS):
        start += 1
    # The next section is the one numbered right after the section that prints the base text, in capitals or not. Any other
    # number first, or none, and nothing says where the text ends: the discussion that follows would be shown as text.
    def section(i):
        printed = REPORT_SECTION.match(flow(blocks[i].text).strip())
        return ROMAN.index(printed.group(1)) if printed and printed.group(1) in ROMAN else None

    own = next((n for i in range(at - 1, -1, -1) if blocks[i].page > 1 and (n := section(i)) is not None), None)
    if own is None:
        raise NotFound("no numbered section of the report above the base text")
    stop = next((i for i in range(start, len(blocks)) if section(i) is not None), None)
    if stop is None or section(stop) != own + 1:
        raise NotFound(f"the section behind the base text in section {ROMAN[own]} is not the next one of the report")
    # A numbering that goes on behind the heading, or the next section's number inside a paragraph: the heading does not stand where the text ends.
    inside = re.compile(rf"\s{ROMAN[own + 1]}\s*\.\s*[—–-]\s*[A-ZÀ-Ý]")
    if _goes_on(texts, start, stop) or any(inside.search(flow(block.text)) for block in blocks[start:stop]):
        raise NotFound(f"the heading of section {ROMAN[own + 1]} behind the base text does not stand where the text ends")
    return _range(blocks, start, stop - 1, "Base text of the discussion in committee")


def printed_behind(blocks, found: Found) -> tuple[set, set]:
    """What the main document prints around the end of the bill: (its last paragraph in each language, the paragraphs behind the
    King's closing line by the text). An adopted text can print the same tables behind the same article without a heading."""
    at = {b.anchor: i for i, b in enumerate(blocks)}
    end = at[found.to_anchor]
    closing = next((i for i in range(end + 1, min(end + 1 + CLOSING_WITHIN, len(blocks))) if GIVEN.search(flow(blocks[i].text)) or GIVEN_ALONE.match(norm(blocks[i].text))), None)
    if closing is None:
        return set(), set()
    last = {norm(b.text) for b in blocks[max(at[found.from_anchor], end - 1):end + 1]}
    return last, {norm(b.text) for b in blocks[closing + 1:]} - last


def _goes_behind(texts, i: int, behind: tuple[set, set]) -> bool:
    """Whether what the main document prints behind the King's line starts here: directly after the bill's last paragraph."""
    last, after = behind
    if texts[i - 1] not in last:
        return False
    for text in texts[i:i + BEHIND_WITHIN]:
        if text not in after or len(text) >= BEHIND_MIN:
            return text in after
    return False


def _first_opening(blocks, texts, opens) -> int | None:
    """The first heading of an article or division, or address to the Chamber, after the first page."""
    return next((i for i, t in enumerate(texts) if blocks[i].page > 1 and (opens.match(t) or t.rstrip(",") in ADDRESS)), None)


def _text_without_closing_formula(blocks, texts, start: int, label: str, behind: tuple[set, set] = (set(), set())) -> Found:
    """The text that opens at this block of a document that prints nothing else behind its cover. It ends at the closing
    "Brussel, <date>" or where the annexes start: a bill's annexes follow the King's signature and are outside its version,
    so they are left out here too."""
    start = _with_twin(blocks, texts, _after_address(texts, start), next(i for i, b in enumerate(blocks) if b.page > 1))
    start = _with_part_heading(texts, start, next(i for i, b in enumerate(blocks) if b.page > 1) - 1)
    stop = next((i for i in range(start + 1, len(blocks)) if CLOSING.match(texts[i]) or _opens_annex(blocks, texts, i) or _goes_behind(texts, i, behind)), None)
    end = len(blocks) - 1
    if stop is not None:
        end = _with_part_heading(texts, stop, start) - 1
    else:
        while end > start and _trailing(blocks[end]):
            end -= 1
    return _range(blocks, start, end, label)


def _with_part_heading(texts, at: int, after: int) -> int:
    """The headings of a part ("EERSTE DEEL", "PREMIÈRE PARTIE") directly above a block belong to what opens there: an annex, or
    the text itself (56K0853007). Never back to the block `after`."""
    while at - 1 > after and PART_ALONE.match(texts[at - 1]):
        at -= 1
    return at


def find_in_adopted(blocks, legislature: int, dossier: str, number: str, behind: tuple[set, set] = (set(), set())) -> Found:
    """legislature, dossier, number: which document this is, to read a statement that its text is the same as another
    document's ("... is dezelfde als de tekst aangenomen door de commissie (DOC 56 0288/003)"). behind: printed_behind() of
    the main document."""
    texts = [norm(b.text) for b in blocks]
    cover = [_undoubled(t) for i, t in enumerate(texts) if blocks[i].page == 1]
    part = next((m for t in cover for m in [PART.search(t)] if m), None)
    opens = PART_START if part else START
    split = any(SPLIT_OFF.search(t) for t in cover)
    label = _adopted_label(cover)
    start = _first_opening(blocks, texts, opens)
    if start is None and part:
        raise NotFound(f"holds only {_part_held(part.group(1))} of the bill, and none of them is printed in it", "partial-pointer")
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
                raise NotFound("says its text is the same as another document's, without naming exactly one document of this dossier", "ambiguous-pointer")
        raise NotFound("no first article, first division or address to the Chamber after the first page")
    found = _text_without_closing_formula(blocks, texts, start, label, behind)
    return replace(found, split=split, part=_part_held(part.group(1)) if part else "")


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
    stored, [(document code, why none was found)]). A document that holds only some articles, or a second bill the committee
    split off, is no version of the bill: where its text stands is stored apart (TextPart), and the reason says what it
    holds. A dossier with versions declared by an editor is left alone.
    Call inside a transaction."""
    from .bulktexts import version_documents
    from .models import TEXT_ROLES, TextBlock, TextPart, TextStage

    TextPart.objects.filter(document__dossier=dossier).delete()
    if TextStage.objects.filter(dossier=dossier, origin="editor").exists():
        return 0, []
    TextStage.objects.filter(dossier=dossier).delete()
    found: list[tuple[object, Found]] = []
    problems: list[tuple[str, str]] = []
    behind: tuple[set, set] = (set(), set())
    for doc in version_documents(dossier):
        if not hasattr(doc, "text"):
            continue
        blocks = list(TextBlock.objects.filter(doc_text=doc.text, role__in=TEXT_ROLES).only("anchor", "page", "language", "text"))
        try:
            if doc.is_main:
                item = find_in_main(blocks, doc.type_label, dossier.title)
                behind = printed_behind(blocks, item)
            else:
                item = find_in_adopted(blocks, dossier.legislature, dossier.number, doc.number, behind)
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
            stage.from_anchor, stage.to_anchor = item.from_anchor, item.to_anchor
            sizes = [len(stage.paragraphs(language)) for language in ("nl", "fr")]
            if min(sizes) and max(sizes) - min(sizes) > max(3, MAX_LANGUAGE_GAP * max(sizes)):
                problems.append((doc.code_raw, f"the Dutch and French texts found differ too much in length ({sizes[0]} and {sizes[1]} paragraphs)"))
                continue
            if item.part or (item.split and continued):
                kind, holds = ("articles", item.part) if item.part else ("split-off", "a split-off bill")
                TextPart.objects.create(document=doc, kind=kind, holds=holds, label=label, from_anchor=item.from_anchor, to_anchor=item.to_anchor, finder_version=FINDER_VERSION)
                problems.append((doc.code_raw, f"holds only {item.part} of the bill" if item.part else
                                 f"a bill split off by the committee; document {continued} is taken as the one that continues this bill"))
                continue
            continued = doc.number if item.split else continued
        stage.save()
        made[doc.number] = stage
    return len(made), problems


def _covers(pages: tuple, stage) -> bool:
    """Whether the pages a statement names hold the whole of that stage's text (they may hold more: annexes)."""
    from .models import TextBlock

    held = dict(TextBlock.objects.filter(doc_text=stage.document.text, anchor__in=[stage.from_anchor, stage.to_anchor]).values_list("anchor", "page"))
    return pages[0] <= held[stage.from_anchor] and held[stage.to_anchor] <= pages[1]
