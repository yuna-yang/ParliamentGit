"""Read a committee report: its numbered parts, the passages of its article-by-article discussion, and the sentences
in which it prints a vote of the committee.

A report (VERSLAG / RAPPORT) is prose in two columns. What this reader takes from it is what the report itself marks:

* the reading it reports on, from the words of its first page ("Verslag van de eerste lezing", "Rapport de la
  deuxième lecture"); a report that prints neither says nothing about a reading;
* its parts, from the headings in capitals that a Roman numeral opens ("III. — ARTIKELSGEWIJZE BESPREKING EN
  STEMMINGEN", "III. — DISCUSSION DES ARTICLES ET VOTES", "III. STEMMINGEN") or that are the heading of the
  article-by-article discussion without a numeral. What a heading is follows from the parts of its title, in Dutch and
  French (_classify): the discussion of the articles; the votes; a vote on something else than the articles (the
  considerations and requests of a resolution, an amendment, the meeting under article 82.1 of the Rules), whose
  article headings, if it prints any, follow no text the report names; and a lettered subdivision of the general
  discussion that prints article headings and is closed by the next lettered heading (the minister's replies article by
  article), which is read as discussion of the articles;
* inside the discussion and the voting parts: the passages an article heading opens (legislation.passages), each tied
  to the article numbers its heading prints and to nothing else;
* in those same parts: the sentences that state a vote ("Artikel 5 wordt eenparig aangenomen.", "Verzoek 3 wordt
  eenparig aangenomen.", "L'article 5 est adopté à l'unanimité."). A sentence is kept as printed, with the block it
  stands in. No outcome is derived from it: the record is the sentence, never a status of an article or an amendment.
  It is filed under the passage it is printed in, except when it names articles and the dotted heading of that passage
  prints none of them. A sentence that the end of a block cuts is read on in the next blocks of its language. Beside
  the passive form: numbered withdrawals said in another sentence, the committee's own decision on a request or a
  position in the active voice, and a further request, each from a closed list of words;
* outside those parts: only a sentence that prints a result of the vote (unanimity, a count, a vote by name) or a
  withdrawal of numbered amendments, and that is not quoted. A sentence of the discussion that speaks of adopting or
  rejecting something is no vote of the committee.

The discussion ends where the report is signed ("De rapporteur, ...", "Le rapporteur, ...") or where an annex or a
note of the legal service starts; article headings printed there are counted and not read.

Pure: blocks in, positions out. Deterministic, standard library only, no language model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from .passages import (ARTICLE_NUMBER, DIVISION, Found, Heading, article_key, cut_lines, find_passages, heading_lines, is_dotted,
                       number_order, read_heading)

REPORTS_VERSION = "reports-0.7"

ARTICLES, VOTES, OTHER = "article-discussion", "votes", "other"
SECTION_KINDS = [(ARTICLES, "article-by-article discussion"), (VOTES, "votes"), (OTHER, "other part of the report")]
HEADING_MAX = 160
HEADING_LINES = 4  # a heading of a part stands on at most this many lines
SAME_HEADING_WITHIN = 3  # blocks between the Dutch and the French heading of one part
COVER_PAGES = 1

_SPACES = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u00ad": "", "’": "'", "‘": "'"})
_NUMERAL = re.compile(r"^([IVX]{1,6})\s*\.?\s*[—–-]+\s*(\S.*)$")
# A numeral without its dash ("III. STEMMINGEN"): taken only before a title that is recognised, so the initials of a
# name in capitals ("V. PEETERS") open no part.
_NUMERAL_BARE = re.compile(r"^([IVX]{1,6})\s*\.\s+(\S.*)$")
_AND = r"(?:en|et|[—–-])"
_A_VOTE = r"(?:stemming(?:en)?|votes?)"
_ARTICLES_TITLE = re.compile(r"(?:artikel(?:s)?gewijze (?:toelichting en )?bespreking|bespreking van de artikelen|bespreking van het enig artikel|"
                             r"discussions? des articles|discussion de l'article unique|examen des articles)"
                             rf"(?: ?{_AND} ?{_A_VOTE})?|(?:bespreking|discussion) ?{_AND} ?{_A_VOTE}", re.IGNORECASE)
_VOTES_TITLE = re.compile(_A_VOTE, re.IGNORECASE)
# A title that opens with a word for a discussion or a vote and names a vote further on votes on something of its own
# (considerations and requests, an amendment); the meeting under article 82.1 of the Rules votes on the adopted text.
_OPENS_DEBATE = re.compile(r"(?:bespreking|stemming(?:en)?|voorstelling|discussion|votes?|examen|pr[ée]sentation)\b", re.IGNORECASE)
_NAMES_VOTE = re.compile(rf"\b{_A_VOTE}\b", re.IGNORECASE)
_SECOND_MEETING = re.compile(r"(?:vergadering met toepassing van artikel|réunion en application de l'article) 82\.1\b", re.IGNORECASE)
_READING = (("first", re.compile(r"\b(?:eerste lezing|première lecture)\b", re.IGNORECASE)),
            ("second", re.compile(r"\b(?:tweede lezing|deuxième lecture)\b", re.IGNORECASE)))
_REPORT_WORD = re.compile(r"^(?:aanvullend\s+)?verslag\b|^rapport\b", re.IGNORECASE)
# Where the report proper ends: its signature, or the heading of what is printed behind it.
_SIGNED = re.compile(r"^(?:De|Het|Le|La|Les)\s+(?:rapporteurs?|rapportrices?|rapporteuses?|verslaggevers?|verslaggeefsters?)\s*,", re.IGNORECASE)
_BEHIND = re.compile(r"^(?:BIJLAGEN?|ANNEXES?)\b|^NOTA TER ATTENTIE\b|^NOTE (?:À|A) L'ATTENTION\b|^WETGEVINGSTECHNISCHE NOTA\b|^NOTE DE LÉGISTIQUE\b")

# ---------------------------------------------------------------- sentences that print a vote

# The end of a sentence: a closing mark, a space, and a capital or an opening quotation mark. Not after an
# abbreviation the Chamber prints before a number or a name ("nr. 3", "art. 5", "blz. 12", "M. Dupont").
_ABBREVIATION = re.compile(r"(?:\b(?:nrs?|nos?|n°|art|blz|pp?|cf|vgl|bv|enz|etc|dhr|mevr|mr|mw|M|MM|Mme|Mmes|Dr|Prof|DOC|doc|al|par|lid|resp|vs|c\.s|e\.a|o\.a|d\.w\.z|m\.b\.t|i\.v\.m)"
                           r"|\b[A-Z])\.$")
# The letter of an item ends a sentence all the same: "... naar considerans F. Amendement nr. 3 wordt verworpen."
_ITEM_LETTER = re.compile(r"\b(?:consideransen|considerans|considérants?|punten|punt|points?)\s+(?:[A-Z]\s+(?:à|tot|en|et)\s+)?[A-Z]\.$", re.IGNORECASE)
_BREAK = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][”»\"])|(?<=[.!?][”»\"][”»\"]))\s+(?=[A-ZÀ-ÝŒ“\"«(])")
_RULE = re.compile(r"\s*(?:\*\s*){2,}|(?<=[.!?])\s+\*(?=\s)")  # "* * *", or one star: printed between two things; no sentence crosses it
_BROKEN = "\x01"  # stands, inside this module only, where a line end broke a word after its hyphen
_HYPHENS = ("-", "\u2010", "\u2011")
_BROKEN_WORD = re.compile("[-\u2010\u2011]\x01")

# A vote sentence is: what is voted on, a passive verb, and a participle that states the result. Each language names
# the objects the reports vote on; the word "lid" alone is a member, so it counts only with its number.
_NOUN_NL = (r"(?:artikel(?:en|es|s)?|art\.|ame(?:n|nd)ement(?:en)?|subamendement(?:en)?|wijziging(?:en)?|overweging(?:en)?|verklaring(?:en)?|vraag|"
            r"wetsontwerp(?:en)?|wetsvoorstel(?:len)?|voorstel(?:len)?|ontwerp(?:en)?|geheel|opschrift|hoofdstuk(?:ken)?|titel|bijlagen?|consideransen|considerans|"
            r"verzoek(?:en)?|punt(?:en)?|stellingname(?:s|n)?|bepaling(?:en)?|tekst|onderde(?:el|len)|paragraaf|afdeling|streepje|aanbeveling(?:en)?|"
            r"(?:eerste|tweede|derde|vierde|vijfde|zesde|zevende|achtste|negende|tiende) lid)(?![\w-])")
_NOUN_FR = (r"(?:articles?|art\.|amendements?|sous-amendements?|projets?|propositions?|ensemble|intitulés?|chapitres?|titres?|annexes?|considérants?|demandes?|"
            r"points?|dispositions?|texte|modifications?|déclarations?|alinéas?|paragraphes?|sections?|tirets?|recommandations?|prises? de position)(?![\w-])")
_THING_NL = (r"(?:(?:Het|De|Dit|Deze|Elk|Elke|Alle|Dat|Die)\s+)?"
             r"(?:(?:aldus|en|niet|in|lezing|aangenomen|aangehouden|wetgevingstechnisch|taalkundig|legistiek|inhoudelijk|vormelijk|alsook|enig|enige|"
             r"aan de commissie voorgelegde|door [^.]{1,80}?ingediende|"
             r"[a-zà-ÿ-]+(?:de|te|ne|ge|re|le|se|ke|pe|me|ve|fe|ie|we|che)),?\s+){0,14}?" + _NOUN_NL)
_THING_FR = (r"(?:(?:L'|Le |La |Les |Cet |Cette |Ces )\s*)?"
             r"(?:(?:nouvel|nouveaux?|nouvelles?|même|dernier|dernière|premier|première|deuxième|second|seconde|seul|unique|autres?)\s+)?" + _NOUN_FR)
# What a report prints before the thing: a connecting word, and the label of the item ("C. Intitulé", "B. Demandes Demande 1", "XIV.1").
_LINK_NL = r"(?:(?:Gelet (?:evenwel )?op|Ingevolge|Mits|Na)[^.]{1,120}?|Om die reden|Vervolgens|Daarna|Ten slotte|Tenslotte|Tot slot|Meer specifiek|Meer bepaald|Bijgevolg|Derhalve|Aldus|Dientengevolge|Ook|Tevens|Eveneens|Uiteindelijk)"
_LINK_FR = r"(?:(?:Compte tenu|À l'issue|Moyennant|Toutefois, compte tenu)[^.]{1,120}?,|Toutefois|Ensuite|Enfin|Puis|Par conséquent|En conséquence|Finalement|Plus spécifiquement|Plus précisément|Dès lors|Aussi|Par ailleurs)"
_HEADING = r"(?:Verklaring|Déclarations?|Considérants?|Consideransen?|Verzoek(?:en)?|Demandes?|Points?|Punt(?:en)?|Intitulé|Opschrift)\b[^.]{0,60}?(?:\.\d+[^.]{0,30}?)?\s+(?=(?:De|Het|Les?|La)\s|L')"
_LABEL = (rf"(?:{_HEADING})?" + r"(?:(?:[IVXL]+(?:\.\d+)+|\d+(?:\.\d+)+|[A-Z]\.|Art\.\s*\d\S*(?:\s+(?:à|tot|en|et)\s+\d\S*)?(?:\s*\([^)]*\))?)\s+"
          r"(?:(?!(?:Het|De|Dit|Deze|L'|Le|La|Les|Cet|Cette|Ces)\b)[^\s.]+\s+){0,6}?)?")
_QUOTED = re.compile(r"“[^“”]*”|«[^«»]*»|\"[^\"]*\"")  # what a sentence quotes is not what it states
# A relative clause between commas describes what is voted on; it is set aside before the tests below.
_ASIDE = re.compile(r",\s*(?:(?:dat|die|waarbij|waarin|waarvan|qui|que|dont)\b|tel(?:le)?s? qu(?:e\b|['’]))(?:(?!\b(?:est|sont|wordt|worden)\s+(?:[\w-]+\s+)?(?:adopt|rejet|retir|approuv|aangenomen|verworpen|ingetrokken|goedgekeurd))[^,])*(?=,)", re.IGNORECASE)


@dataclass(frozen=True)
class _Grammar:
    pronoun: re.Pattern  # "Het wordt ...": the sentence speaks of what the one before it names
    thing_first: re.Pattern  # "Artikel 5 wordt ..."
    verb_first: re.Pattern  # "Vervolgens wordt artikel 5 ..."
    verb: re.Pattern
    past: tuple
    result: re.Pattern
    relative: re.Pattern  # in a subject that names an amendment: what the amendment does, up to the verb
    clause: re.Pattern  # a clause between the thing and the result: the sentence says something else
    hedge: re.Pattern  # what may, must or would happen is no vote
    by_before: re.Pattern  # "par les amendements adoptés": the participle describes a noun, it is not the verb
    noun_after: re.Pattern  # "de aangenomen amendementen": the same, before the noun


_GRAMMARS = {
    "nl": _Grammar(
        pronoun=re.compile(r"^(?:Over (?:dit|deze) [^,]{1,80},\s+)?(?:[Hh]et|Hij|Zij|Ze|Dit|Deze|Die)\s+(?=(?:wordt|worden)\s)"),
        thing_first=re.compile(rf"^(?:{_LINK_NL}\s*,?\s+)?{_LABEL}(?P<thing>{_THING_NL}.*?)(?=\b(?:wordt|worden|werd|werden)\b)", re.IGNORECASE),
        verb_first=re.compile(rf"^(?:{_LINK_NL}|Bij naamstemming|Met [^.]{{1,60}}?(?:stemmen|onthoudingen))\s*,?\s+(?:wordt|worden|werd|werden)\s+(?={_THING_NL})",
                              re.IGNORECASE),
        verb=re.compile(r"\b(?:wordt|worden|werd|werden)\b", re.IGNORECASE), past=("werd", "werden"),
        result=re.compile(r"\b(?:aangenomen|verworpen|ingetrokken|goedgekeurd)\b", re.IGNORECASE),
        relative=re.compile(r"\b(?:dat|die)\b(?=[^.]*?\b(?:strekt|strekken|vervangt|vervangen|opheft|opheffen|invoegt|invoegen|invoert|invoeren|wijzigt|wijzigen|aanvult|"
                            r"aanvullen|bevat|bevatten|omvat|omvatten|beoogt|beogen|wenst|wensen)\b)[^.]*?(?=,?\s*\b(?:wordt|worden|werd|werden)\b)", re.IGNORECASE),
        clause=re.compile(r"\b(?:dat|die|waarbij|waarin|omdat|zodat)\b", re.IGNORECASE),
        hedge=re.compile(r"\b(?:zou|zouden|moet|moeten|kan|kunnen|kon|konden|mag|mogen|zal|zullen|dient|dienen|hoeft|indien|ingeval|wanneer|tenzij|bepaalt)\b",
                         re.IGNORECASE),
        by_before=re.compile(r"(?!)"), noun_after=re.compile(r"\s+(?:amendement(?:en)?|tekst(?:en)?|wet(?:ten)?|resoluties?|op \d)\b", re.IGNORECASE)),
    "fr": _Grammar(
        pronoun=re.compile(r"^(?:Il|Elle|Ils|Elles|Celui-ci|Celle-ci|Ceux-ci|Celles-ci)\s+(?=(?:est|sont|a été|ont été)\s)"),
        thing_first=re.compile(rf"^(?:{_LINK_FR}\s*,?\s+)?{_LABEL}(?P<thing>{_THING_FR}.*?)(?=\b(?:est|sont|a été|ont été)\b)", re.IGNORECASE),
        verb_first=re.compile(r"(?!)"),
        verb=re.compile(r"\b(?:est|sont|a été|ont été)\b", re.IGNORECASE), past=("a été", "ont été"),
        result=re.compile(r"\b(?:adopt+|rejet|retir|approuv)(?:é|ée|és|ées)(?![\w-])", re.IGNORECASE),
        relative=re.compile(r"\b(?:qui|que)\b(?=[^.]*?\b(?:remplace|abroge|insère|modifie|complète|vise|tend|contient|contiennent|remplacent|visent|tendent)\b)"
                            r"[^.]*?(?=,?\s*\b(?:est|sont|a été|ont été)\b)", re.IGNORECASE),
        clause=re.compile(r"(?<!ainsi )(?<!tel )(?<!telle )(?<!tels )(?<!telles )\b(?:que|qu|qui)\b", re.IGNORECASE),
        hedge=re.compile(r"\b(?:doit|doivent|devrait|devraient|devra|devront|peut|peuvent|pourrait|pourraient|pourra|pourront|sera|seront|serait|seraient|soit|soient|"
                         r"ait|aient|était|étaient|si|lorsque|lorsqu|afin)\b", re.IGNORECASE),
        by_before=re.compile(r"\bpar (?:le |la |les |l'|des |une? )[\w-]+\s+$|\b(?:basée?s?|fondée?s?|inspirée?s?) sur\b", re.IGNORECASE),
        noun_after=re.compile(r"\s+(?:le \d|en (?:19|20)\d\d)")),
}
_QUOTED_SUBJECT = re.compile(r"^\s*,?\s*(?=(?:wordt|worden|est|sont)\b)")
# A past tense also tells of earlier votes: it counts only with a printed count or a vote by name, and never where the
# sentence names a year, another reading or the plenary.
_COUNTED = re.compile(r"naamstemming|vote nominatif|\bstem(?:men)?\b|\bvoix\b|\btegen (?:\d+|één|een)\b", re.IGNORECASE)
_EARLIER = re.compile(r"\b(?:in|en) (?:19|20)\d\d\b|eerste lezing|première lecture|en (?:séance )?plénière|la plénière a|plenaire vergadering", re.IGNORECASE)
# What makes a sentence outside the voting parts a vote of record: its printed result, or numbered amendments withdrawn.
_NUMBER_NL = r"(?:\d+|één|een|twee|drie|vier|vijf|zes|zeven|acht|negen|tien|elf|twaalf|dertien|veertien|vijftien|zestien|zeventien)"
_NUMBER_FR = r"(?:\d+|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|dix-sept)"
_FORMULA = re.compile(rf"eenpari|à l'unanimité|naamstemming|vote nominatif|stemuitslag|vote identique|même vote|\b{_NUMBER_NL} (?:stem|stemmen|tegen {_NUMBER_NL})\b|"
                      rf"\b{_NUMBER_FR} (?:voix|contre {_NUMBER_FR}|abstentions?)\b|\b{_NUMBER_NL} onthouding(?:en)?\b", re.IGNORECASE)
_WITHDRAWN = re.compile(r"\b(?:ingetrokken|retirée?s?)(?![\w-])", re.IGNORECASE)
_NUMBERED = re.compile(r"amendement(?:en|s)?\s*(?:nrs?\.?|nos?|n\s?°s?)?\s*\d", re.IGNORECASE)
# Two results printed as a sentence of their own shape: the committee's opinion on a part of a bill (a report on a budget
# section prints no other vote), and a roll call said to be the same for further articles.
_STATED = {"nl": re.compile(r"^(?:Met [^.]{1,80}? )?(?:[Dd]e commissie\b[^.]{0,80}?\bbrengt|brengt de commissie)\b.{0,200}?\b(?:gunstig|ongunstig) advies uit\b|"
                           r"^De uitslag van de (?:naam)?stemming is dezelfde voor\b"),
           "fr": re.compile(r"^(?:Par [^.]{1,80}?, )?[Ll]a commission\b[^.]{0,80}?\b(?:émet|a émis)\b.{0,200}?\bavis (?:favorable|défavorable)\b|"
                            r"^(?:Ce vote(?: nominatif)?|Le résultat du vote(?: nominatif)?) est (?:le même|identique) pour\b")}
# An article named for something else than the vote: an article of the Chamber's Rules, or the article heading that is
# printed glued before the sentence.
_NOT_NAMED = re.compile(r"(?i:\b(?:artikel|article|art\.)\s*\d[\d./]*(?:,?\s*§\s*\d+)?\s*(?:van (?:het|dit) (?:Kamer)?reglement|van het Reglement van de Kamer|du Règlement|Rgt\b))|"
                        r"\bArt\.\s*\d\S*(?:\s+(?:à|tot|en|et)\s+\d\S*)?(?:\s*\([^)]*\))?\s+(?=(?:De|Het|Les?|La)\s|L')")
_ADVICE_WORD = re.compile(r"\b(?:advies uit|avis (?:favorable|défavorable))\b")
# The article numbers a sentence names ("de artikelen 9.1.20 en 9.1.21", "l'article 7.2.2"), for _elsewhere.
_NAMED = re.compile(rf"\b(?:artikel(?:en)?|articles?|art\.)\s*({ARTICLE_NUMBER}(?![\d°])(?:\s*(?:,|en|et|tot en met|tot|à|[-–])\s*"
                    rf"(?:(?:art\.|artikel|article)\s*)?{ARTICLE_NUMBER}(?![\d°]))*)", re.IGNORECASE)
_ONE_NUMBER = re.compile(ARTICLE_NUMBER, re.IGNORECASE)
_WHOLE = re.compile(r"\b(?:geheel|gehele|ensemble)\b", re.IGNORECASE)
_NAMES = (("amendment", re.compile(r"\b(?:sub|sous-)?amendement", re.IGNORECASE)), ("article", re.compile(r"\b(?:artikel|article|art\.)", re.IGNORECASE)))
ARTICLE, AMENDMENT, TEXT, UNNAMED = "article", "amendment", "text", "unnamed"
VOTE_KINDS = [(ARTICLE, "names an article first"), (AMENDMENT, "names an amendment first"), (TEXT, "names the text as a whole, another part of it or another thing voted on"),
              (UNNAMED, "names nothing itself: it speaks of what the sentence before it names")]
# A sentence that a block, a column or a page cuts: it has no closing mark, and the text goes on in lower case or with
# the count of a vote.
_ENDED = re.compile(r"(?:[.!?:;][”»\")\]]*|\*)$")
_CARRIES_ON = re.compile(r"(?:[a-zà-öø-ÿœ]|\d+\s+(?:tegen|voix|contre|stemmen|en|et|tot|à)\b)")
CONTINUED_WITHIN = 6  # blocks: how far ahead the block that carries a cut sentence on may stand
CONTINUED_BLOCKS = 3  # one sentence is read on over at most this many further blocks
SENTENCE_MAX = 600  # characters; a longer stretch is a paragraph the splitter did not cut, not one printed vote line


def one_line(rows: list[str]) -> str:
    """Stored lines on one line, as legislation.pdftext.flow joins them (a hyphen at a line end is kept and the next
    line joined without a space), with a mark where a line end broke a word."""
    out = ""
    for row in rows:
        row = row.strip().translate(_SPACES)
        if not row:
            continue
        if not out:
            out = row
        elif out.endswith(_HYPHENS):
            out += (_BROKEN if len(out) > 1 and out[-2].isalpha() and row[:1].islower() else "") + row
        else:
            out += " " + row
    return " ".join(out.split())


def sentences(text: str) -> list[str]:
    """A paragraph on one line, cut into its sentences. An abbreviation before a number or a name ends no sentence."""
    out = []
    for stretch in _RULE.split(text):
        start = 0
        for match in _BREAK.finditer(stretch):
            if _ABBREVIATION.search(stretch[start:match.start()]) and not _ITEM_LETTER.search(stretch[start:match.start()]):
                continue
            out.append(stretch[start:match.start()].strip())
            start = match.end()
        out.append(stretch[start:].strip())
    return [s for s in out if s]


@dataclass(frozen=True)
class Vote:
    block: int  # index of the block the sentence stands in
    language: str  # nl | fr
    sentence: str  # as printed, on one line
    kind: str  # article | amendment | text | unnamed: what the sentence names first; nothing about the result
    line: int = 0  # the stored line of the block where the stretch that holds the sentence starts (stretches end at article headings)
    named: tuple = ()  # the article keys the sentence names


# Words the extracted text can print with spaces inside: a letter-spaced line, or a word broken at a line end without its
# hyphen ("aangeno men"). Mended for reading only, and only these: the participles that state a result, and the one
# whole line of a vote on one article. The sentence is stored as the text has it.
def _spaced(word: str) -> str:
    return " ?".join(word)


_PARTICIPLES = [(word, re.compile(rf"\b{_spaced(word)}\b")) for word in ("aangenomen", "verworpen", "ingetrokken", "goedgekeurd")]
_SPACED_ARTICLE = re.compile(rf"^{_spaced('Artikel')} (\d(?: ?\d){{0,3}}) {_spaced('wordt')} {_spaced('aangenomen')} {_spaced('met')} "
                             r"(\d+ tegen \d+ stemmen(?: en \d+ onthouding(?:en)?)?\.)$")


def _mended(sentence: str) -> str:
    if line := _SPACED_ARTICLE.match(sentence):
        return f"Artikel {line.group(1).replace(' ', '')} wordt aangenomen met {line.group(2)}"
    for word, pattern in _PARTICIPLES:
        sentence = pattern.sub(word, sentence)
    return sentence


_COUNT_NL = (rf"(?:met )?{_NUMBER_NL} (?:stem(?:men)? )?tegen {_NUMBER_NL}(?: stem(?:men)?)?|met {_NUMBER_NL} stem(?:men)?")
_COUNT_FR = rf"par {_NUMBER_FR} voix(?: contre {_NUMBER_FR})?"
# The verb and the printed count with nothing between them but words of order: the participle was left out in print
# ("De artikelen worden achtereenvolgens 13 tegen 2 stemmen."). Only as the end of the sentence.
_NO_PARTICIPLE = {
    "nl": re.compile(rf"\b(?:wordt|worden)\s+(?:(?:vervolgens|achtereenvolgens|daarna|eveneens|aldus|ten slotte|bij naamstemming),?\s+){{0,3}}(?:{_COUNT_NL})"
                     rf"(?:,? en {_NUMBER_NL} onthouding(?:en)?)?\s*\.$"),
    "fr": re.compile(rf"\b(?:est|sont)\s+(?:(?:ensuite|successivement|enfin|également),?\s+){{0,3}}(?:par vote nominatif,?\s+)?{_COUNT_FR}"
                     rf"(?:,? et {_NUMBER_FR} abstentions?)?\s*\.$")}
# The committee as the subject of an active verb, on a request put to it: for hearings, opinions, a translation, a list.
# Never its report, a bill or an article: the reports print those votes in the passive, and in the active voice they
# tell of other votes. "commission" in lower case: with a capital it is the European Commission.
_REQUESTED = {
    "nl": re.compile(r"^(?P<lead>[^“”«»\"]{0,200}?)\b(?:(?:[Dd]e|[Uu]w) commissie(?: voor [^,.]{1,80}?)? (?P<verb>heeft|verwerpt|aanvaardt|onderschrijft|hecht)|"
                     r"(?P<inverted>heeft|verwerpt|aanvaardt|onderschrijft|hecht) (?:de|uw) commissie)\b(?P<rest>[^.]{0,100}?\b(?:het|de|dit|deze|hun) "
                     r"(?:verzoek(?:en)?|vraag|voorstel|suggestie|lijst|standpunt)(?![\w-])(?! van (?:wet|resolutie)).*)$"),
    "fr": re.compile(r"^(?P<lead>[^“”«»\"]{0,200}?)\b(?:[Ll]a|[Vv]otre) commission(?: des? [^,.]{1,80}?| de l['’][^,.]{1,60}?)? "
                     r"(?P<verb>a (?:(?:ensuite|également|alors|enfin) )?(?:rejeté|adopté|approuvé|accepté)|rejette|adopte|approuve|accepte|souscrit|se rallie)\b"
                     r"(?P<rest>[^.]{0,100}?\b(?:la|cette|sa|leur|les|ces|ses|à la|au) (?:point de vue|demandes?|propositions?(?! de (?:loi|résolution))|requête|suggestion|liste|position)\b.*)$")}
_DECIDED_NL = re.compile(r"\b(?:verworpen|aangenomen|goedgekeurd|aanvaard|afgewezen)\b")
# A withdrawal of amendments said by their author, announced, or in a relative clause; present tense only, so neither
# one that is to come ("seront retirés", "va retirer") nor one of the past. The sentence names a numbered amendment.
_AMENDMENT_NL, _NUMBERS_NL = r"(?:sub)?amendement(?:en)?", r"(?:sub)?amendement(?:en)?\s+nrs?\.?\s*\d"
_NUMBERS_FR = r"(?:sous-)?amendements?\s*n\s?(?:°s|os|°|o)\s*\d"
_SPEAKER_NL = (r"(?:de heer|mevrouw|hij|zij|ze|de spreker|de spreekster|de indiener|het lid|de [\w-]+-fractie)"
               r"(?:(?:\s+(?:[Vv]an|[Dd]e|[Dd]en|[Dd]er))*\s+[A-ZÀ-Ý][\w’'-]+){0,4}(?:\s+\([^()]*\))?")
_BETWEEN_NL = r"(?:\s+(?:vervolgens|daarop|daarna|dan|evenwel|ook|tevens|hierop|zijn|haar|hun|het|de|oorspronkelijke?))*"
_WITHDRAWS = {
    "nl": (re.compile(rf"\btrek(?:t|ken)\b{_BETWEEN_NL}(?:\s+{_SPEAKER_NL})?{_BETWEEN_NL}\s+{_AMENDMENT_NL}\b"
                      r"[^;:]{0,120}?(?<!\bnr)\bin\b(?=\s*(?:[,.;]|en\b|ten voordele\b|aangezien\b|omdat\b|na\b|ten (?:voordele|gunste) van\b|\(|$))"),
           re.compile(rf"\b(?:geeft|deelt|kondigt)\b[^;:]{{0,80}}?\b(?:aan|mee)\b(?:(?!\b(?:wens|wenst|wensen|wil|willen|zal|zou)\b)[^;:]){{0,120}}?\b{_NUMBERS_NL}"
                      r"(?:(?!\b(?:wens|wenst|wensen|wil|willen|zal|zou)\b)[^;:]){0,80}?\bin te trekken\b"),
           re.compile(rf"\b(?:deelt mee|geeft aan|kondigt aan|meldt|verklaart|zegt|preciseert|laat weten|antwoordt)\b[^;:]{{0,10}}?\bdat\b[^;:]{{0,160}}?\b{_NUMBERS_NL}"
                      r"[^;:]{0,60}?\b(?:wordt|worden|is|zijn) ingetrokken\b"),
           re.compile(rf"\b(?:geeft|deelt|kondigt)\b[^;:]{{0,60}}?\b(?:aan|mee)\s+dat\b[^;:]{{0,200}}?\b{_NUMBERS_NL}[^;:]{{0,60}}?\bintrekt\b"),
           re.compile(rf"\b{_NUMBERS_NL}\d*(?:\s*\([^()]*\))?(?:\s+in)?\s*,\s*dat (?:(?:derhalve|dus|bijgevolg|daarmee|hierbij|vervolgens) )?(?:wordt|is) ingetrokken\b")),
    "fr": (re.compile(r"\b(?:annonce|annoncent) le retrait (?:de l['’]|des |de son |de ses )(?:sous-)?amendements?\b"),
           re.compile(r"\bretir(?:e|ent)\b(?:,?\s+(?:ensuite|également|dès lors|alors|par conséquent),?)*\s+(?:son |ses |l['’]|les |leurs? |cet |ces )"
                      r"(?:sous-)?amendements?\b"),
           re.compile(r"\b(?:décide|décident|déclare|déclarent|annonce|annoncent) (?:de )?retirer (?:son |ses |l['’]|les |leurs? |cet |ces )(?:sous-)?amendements?\b"),
           re.compile(rf"\b(?:annonce|indique|signale|précise|fait savoir|déclare|communique|répond)\b[^;:]{{0,10}}?\bqu(?:e\b|['’])[^;:]{{0,160}}?\b{_NUMBERS_FR}"
                      r"[^;:]{0,60}?\b(?:est|sont) retirée?s?\b"),
           re.compile(rf"\b{_NUMBERS_FR}\d*\s*,\s*qui (?:est|se trouve) (?:(?:dès lors|donc|ainsi|par conséquent) )?retiré\b"))}
# A withdrawal that was made, and nothing else. Before it, these make it a question or a wish; anywhere in the sentence,
# these make it denied, conditional, only intended, or something said of another meeting or body.
_ASKED = re.compile(r"\b(?:demande|demandent|propose|souhaite|voudrait|suggère|invite|prie|pourquoi|afin|pour que|vraagt|vragen|stelt voor|wenst|"
                    r"of|waarom|tenzij|si|indien)\b", re.IGNORECASE)
_NOT_DONE = {
    "nl": re.compile(r"\b(?:niet|geen|indien|mocht|als (?:de|het|hij|zij|ze|er|dit|dat)|wil|willen|zou|zouden|overweegt|overwegen|bereid|van plan|"
                     r"plenaire|Senaat|zodra|wanneer|op voorwaarde|in geval van|bij (?:de )?aanneming|hoopt)\b", re.IGNORECASE),
    "fr": re.compile(r"\b(?:ne|quand|lorsque|regrette|envisage|plénière|Sénat|à condition|pour autant que|en cas d['’]adoption|dès qu|au cas où|espère)(?:\b|(?<=qu))|\bn['’](?=[a-zàâéèêîôû])|\bs['’]ils?\b|\bsi (?:le|la|les|on|cela)\b",
                     re.IGNORECASE)}


def _withdraws(bare: str, language: str) -> bool:
    if "?" in bare or not _NUMBERED.search(bare) or _NOT_DONE[language].search(bare) or _EARLIER.search(bare):
        return False
    return any((found := pattern.search(bare)) and not _ASKED.search(bare, 0, found.start()) for pattern in _WITHDRAWS[language])


# A further request of the same kind, in the passive: "Een tweede verzoek van ... werd verworpen met 10 stemmen tegen 3."
# No relative or indirect clause between the request and its verb: that result would be of something else.
_FURTHER_REQUEST = {
    "nl": re.compile(r"^Een (?:tweede|derde|vierde) (?:verzoek|vraag)\b(?:(?!\b(?:dat|die|of|waarbij|waarin)\b)[^.]){0,300}?\b(?:werd|wordt) (?:verworpen|aangenomen)\b"),
    "fr": re.compile(r"^Une (?:deuxième|troisième|quatrième) (?:requête|demande)\b(?:(?!\b(?:qui|que|dont|si)\b)[^.]){0,300}?\b(?:a été|est) (?:rejetée|adoptée)\b")}
# What makes an active sentence a question, a wish, someone's account or an earlier meeting's vote.
_NOT_THIS_VOTE = re.compile(r":|\?|\b(?:volgens|selon|hopelijk|espérons|vorige week|vorige legislatuur|semaine (?:passée|dernière)|législature précédente)\b|"
                            r"\b(?:demande|proposition|requête|suggestion|liste|position)\s+(?:adoptée|approuvée)\s+(?:à l['’]unanimité|par (?:\d|\w+ voix))|"
                            r"\bhecht(?:en)? (?:er ?aan|eraan|belang)\b|\b(?:verzoek|vraag|voorstel|standpunt|lijst) (?:eenparig )?(?:wordt|worden) gesteld\b", re.IGNORECASE)


def _decides_request(sentence: str, bare: str, language: str) -> bool:
    if _FURTHER_REQUEST[language].match(bare):
        return bool(_FORMULA.search(sentence) and not _EARLIER.search(sentence))
    found = _REQUESTED[language].match(bare)
    if found is None or not _FORMULA.search(sentence) or _NOT_THIS_VOTE.search(bare):
        return False
    grammar = _GRAMMARS[language]
    if grammar.clause.search(found.group("lead")) or grammar.hedge.search(found.group("lead")):
        return False
    verb = found.group("verb") or found.group("inverted")
    if verb == "heeft" and not _DECIDED_NL.search(found.group("rest")):
        return False
    past = verb == "heeft" or verb.startswith("a ")
    return not past or bool(_COUNTED.search(sentence) and not _EARLIER.search(sentence))


def read_vote(sentence: str, language: str) -> str | None:
    """What the sentence names first (see VOTE_KINDS) when it prints a vote of the committee; None when it prints
    none. Nothing about the result is read: the record of a vote is the sentence."""
    grammar = _GRAMMARS.get(language)
    if grammar is None or len(sentence) > SENTENCE_MAX:
        return None
    if _STATED[language].match(sentence) and of_record(sentence):
        return ARTICLE if _NAMES[1][1].search(_NOT_NAMED.sub(" ", sentence)) and not _ADVICE_WORD.search(sentence) else TEXT
    if (kind := _read_passive(sentence, language)) is not None:
        return kind
    unquoted = _QUOTED.sub(" ", sentence)
    if _withdraws(unquoted, language):
        return AMENDMENT
    return TEXT if _decides_request(sentence, unquoted, language) else None


def _read_passive(sentence: str, language: str) -> str | None:
    """read_vote for the usual form: what is voted on, a passive verb, the result."""
    grammar = _GRAMMARS[language]
    bare = _ASIDE.sub(" ", _QUOTED.sub(" ", sentence))
    if (relative := grammar.relative.search(bare)) and _NAMES[0][1].search(bare, 0, relative.start()):
        bare = bare[:relative.start()] + bare[relative.end():]
    pronoun = grammar.pronoun.match(bare)
    found = pronoun or grammar.thing_first.match(bare) or grammar.verb_first.match(bare)
    if found is None and sentence.startswith(("“", "«", "\"")) and of_record(sentence):
        found = _QUOTED_SUBJECT.match(bare)  # "“<the title of a heading>”, wordt aangenomen met 15 stemmen"
    if found is None:
        return None
    result = grammar.result.search(bare, found.end()) or _NO_PARTICIPLE[language].search(bare, found.end() - 1)
    if result is None:
        return None
    if result.re is _NO_PARTICIPLE[language]:
        if grammar.clause.search(bare, len(bare.split(" ", 1)[0]), result.start()) or grammar.hedge.search(bare):
            return None
        return _kind(pronoun, found, bare, result)
    if grammar.by_before.search(bare, found.end(), result.start()) or grammar.noun_after.match(bare, result.end()):
        return None
    verbs = list(grammar.verb.finditer(bare, 0, result.start()))
    if not verbs:
        return None
    # An amendment that prints its result is described at length before its verb ("..., tendant à ... que ...,
    # est rejeté par 10 voix contre 5"): there only the words around the verb can turn it into something else.
    described = not pronoun and of_record(sentence) and _NAMES[0][1].search(found.groupdict().get("thing") or "")
    subject = found.start("thing") if found.groupdict().get("thing") else found.end()  # a connecting phrase before it is not tested
    clause_from = verbs[-1].start() if described else max(subject, len(bare.split(" ", 1)[0]))
    hedge_from = max(0, verbs[-1].start() - 30) if described else 0
    if grammar.clause.search(bare, clause_from, result.start()) or grammar.hedge.search(bare, hedge_from, result.end()):
        return None
    if verbs[-1].group().casefold() in grammar.past and (not _COUNTED.search(sentence) or _EARLIER.search(sentence)):
        return None
    return _kind(pronoun, found, bare, result)


def _kind(pronoun, found, bare: str, result) -> str:
    if pronoun:
        return UNNAMED
    thing = _NOT_NAMED.sub(" ", found.groupdict().get("thing") or bare[found.end():result.start()])
    first = min(((hit.start(), name) for name, pattern in _NAMES if (hit := pattern.search(thing))), default=None)
    return first[1] if first else TEXT


def named_articles(sentence: str) -> tuple:
    """The keys of the articles a sentence names, without those of the Chamber's Rules."""
    lists = _NAMED.findall(_NOT_NAMED.sub(" ", sentence))
    return tuple(dict.fromkeys(article_key(number) for found in lists for number in _ONE_NUMBER.findall(found) if number[0].isdigit() or "." in number))


def _elsewhere(heading: Heading, named: tuple) -> bool:
    """The sentence names articles, and the dotted heading before it prints none of them: the report printed a heading in
    between that was not read, or the sentence speaks of the article of the bill that inserts the dotted ones. Headings
    with whole numbers are not tested."""
    if not named or not any(is_dotted(key) for key in heading.articles):
        return False
    if any(key in heading.articles for key in named):
        return False
    if not heading.ends_only:
        return True
    low, high = min(map(number_order, heading.articles)), max(map(number_order, heading.articles))
    return not any(is_dotted(key) and low <= number_order(key) <= high for key in named)


def decides_the_whole(sentence: str) -> bool:
    """The sentence prints the result of the committee's vote on the whole of what it examines ("het geheel", "l'ensemble"),
    or its opinion on a part of a bill: not a vote on a request, an amendment or a single article."""
    return bool(_FORMULA.search(sentence) and (_WHOLE.search(sentence) or _ADVICE_WORD.search(sentence)))


def of_record(sentence: str) -> bool:
    """The sentence prints a result of a vote, or a withdrawal of numbered amendments: what a sentence outside the
    voting parts needs to be taken as an act of the committee."""
    return bool(_FORMULA.search(sentence) or (_WITHDRAWN.search(sentence) and _NUMBERED.search(sentence))
                or any(_withdraws(_QUOTED.sub(" ", sentence), language) for language in _WITHDRAWS))


def _quoted(before: str) -> bool:
    """A quotation opened before this place and not closed: what follows is what another document says."""
    return before.count("“") + before.count("«") > before.count("”") + before.count("»")


def _rows(block) -> list[str]:
    return [line.strip() for line in block.text.split("\n") if line.strip()]


# How a count goes on in a further block, for a sentence that already states its result and a count.
_COUNT_GOES_ON = re.compile(r"(?:tegen|contre|met|par|bij|stemmen|voix|onthouding|abstention|(?:en|et) \S+ (?:onthouding|abstention|stem)|"
                            r"\d+\s+(?:tegen|voix|contre|stemmen|onthouding|abstention))")


def _continued(blocks: list, index: int, stop: int, language: str):
    """The next block that can carry on a sentence left open at the end of block `index`: (its index, the lines before
    its first article heading or title line), or None. Text in two columns stands as a Dutch and a French block in turn,
    so the next block is the next one of the same language (or of undetermined language) before the report ends. It carries the
    sentence on only when it starts in lower case or with a count, and with no heading. Never across a passage of this
    language, or of none, that could not be read (gap_before): what stands there may be the rest of the sentence."""
    for following in range(index + 1, min(stop, index + CONTINUED_WITHIN + 1)):
        block = blocks[following]
        gaps = getattr(block, "gap_before", frozenset())
        if gaps and (language == "und" or gaps & {language, "und"}):
            return None
        if block.language != language and "und" not in (block.language, language):
            continue
        rows = _rows(block)
        cuts = cut_lines(block, dotted=True)
        head = rows[:cuts[0]] if cuts else rows
        if not head or not _CARRIES_ON.match(head[0].translate(_SPACES)) or part_heading(block) is not None:
            return None
        return following, head
    return None


def block_votes(blocks: list, index: int, stop: int, eaten: set, heading_rows: int = 0, strict: bool = False) -> list[Vote]:
    """The vote sentences that start in one block, read stretch by stretch: the lines before its first article heading
    or title line, and the lines after each one up to the next. No sentence runs across such a line, and it is no part of
    a sentence: neither an article heading, a title line nor the heading of a part of the report (on the block's first
    heading_rows lines). A sentence cut at the end of the block is read on into the blocks that carry it on (_continued); eaten holds
    the blocks whose first sentence was read that way, and is added to. A block of undetermined language is read in
    Dutch, then in French. strict, for a block outside the voting parts: only sentences of record (of_record), and none
    inside a quotation that is still open."""
    block = blocks[index]
    languages = (block.language,) if block.language in _GRAMMARS else ("nl", "fr") if block.language == "und" else ()
    if not languages:
        return []
    rows = _rows(block)
    cuts = cut_lines(block, dotted=True)
    out = []

    def read_one(sentence: str, before: str, line: int):
        whole = _mended(_BROKEN_WORD.sub("", sentence))  # read with the broken and the letter-spaced words made whole
        if strict and (not of_record(whole) or _quoted(before) or any(p.search(whole) for p in _NO_PARTICIPLE.values())
                       and not any(g.result.search(whole) for g in _GRAMMARS.values())):
            return None
        read = next(((language, kind) for language in languages if (kind := read_vote(whole, language)) is not None), None)
        return None if read is None else Vote(index, read[0], sentence.replace(_BROKEN, ""), read[1], line, named_articles(whole))

    for number, (start, end) in enumerate(zip([0] + [n + 1 for n in cuts], cuts + [len(rows)])):
        start = max(start, heading_rows)
        if start >= end:
            continue
        stretch, position = one_line(rows[start:end]), 0
        found = sentences(stretch)
        for count, sentence in enumerate(found):
            position = stretch.index(sentence, position)
            if number == 0 and count == 0 and index in eaten:
                continue
            vote = None
            if count == len(found) - 1 and end == len(rows) and not _ENDED.search(sentence):
                joined, last, used = sentence, index, []
                while len(used) < CONTINUED_BLOCKS and (carried := _continued(blocks, last, stop, block.language)) is not None:
                    last, head = carried
                    if _FORMULA.search(joined) and read_one(joined, stretch[:position], start) and not _COUNT_GOES_ON.match(head[0].translate(_SPACES)):
                        break  # a vote line complete but for its full stop: what follows is something else
                    used.append(last)
                    joined = sentences(one_line([joined, *head]))[0]
                    if _ENDED.search(joined):
                        break
                if used and (vote := read_one(joined, stretch[:position], start)) is not None:
                    eaten.update(used)
            vote = vote or read_one(sentence, stretch[:position], start)
            if vote is not None:
                out.append(vote)
    return out


def _holds(passage: Found, index: int, line: int) -> bool:
    """The passage holds the stored line `line` of block `index`: from its heading line to the line before the next heading."""
    if index not in passage.members or (index == passage.start and line < passage.start_line):
        return False
    return not (index == passage.end and passage.end_line is not None and line >= passage.end_line)


# ---------------------------------------------------------------- the parts of a report


@dataclass
class Part:
    kind: str
    title: str  # as printed, the Dutch and the French heading joined by " / "
    start: int
    end: int = 0
    headings: list = field(default_factory=list)
    numeral: str = ""
    follows: bool = True  # article headings in it follow the numbering of the report; False: a vote on something else


@dataclass
class Reading:
    reading: str = ""  # first | second | "" when the first page prints neither
    reading_printed: str = ""  # the words of the first page it was read from
    parts: list = field(default_factory=list)
    passages: list = field(default_factory=list)  # [(index of the part, legislation.passages.Found)]
    votes: list = field(default_factory=list)  # [(index of the part, index of the passage in `passages` or None, Vote)]
    notes: list = field(default_factory=list)  # [(key, message, block index or None)]
    refused: str = ""  # why article headings the report prints could not be read as its discussion of the articles


def _printed(block) -> str:
    return one_line(block.text.split("\n")).replace(_BROKEN, "")


def _classify(title: str) -> tuple[str, bool]:
    """(kind of part, whether article headings in it follow the numbering of the report) of a title without numeral."""
    bare = title.rstrip(" .:")
    if _ARTICLES_TITLE.fullmatch(bare):
        return ARTICLES, True
    if _VOTES_TITLE.fullmatch(bare):
        return VOTES, True
    if _SECOND_MEETING.match(bare) or (_OPENS_DEBATE.match(bare) and _NAMES_VOTE.search(bare)):
        return VOTES, False
    return OTHER, True


def part_heading(block) -> tuple[str, str, str, int, bool] | None:
    """(kind, numeral, title as printed, lines it stands on, follows: see Part) when the block opens with the heading
    of a part of the report: its first lines, in capitals, up to the first line that is not (the text of the part often
    runs on in the same block), the number of a division or an article heading."""
    rows = []
    for row in (line.strip() for line in block.text.split("\n") if line.strip()):
        if len(rows) == HEADING_LINES or row != row.upper() or not re.search(r"[A-ZÀ-Ý]", row) or DIVISION.match(row) or read_heading(row, dotted=True):
            break
        rows.append(row)
    printed = one_line(rows).replace(_BROKEN, "")
    if not printed or len(printed) > HEADING_MAX:
        return None
    numbered = _NUMERAL.match(printed)
    if numbered is None:
        numbered = _NUMERAL_BARE.match(printed)
        if numbered is not None and _classify(numbered.group(2))[0] == OTHER:
            numbered = None
    title = numbered.group(2) if numbered else printed
    if not re.search(r"[A-ZÀ-Ý]{4}", title):
        return None
    kind, follows = _classify(title)
    if not numbered and kind != ARTICLES:
        return None
    return kind, numbered.group(1) if numbered else "", printed, len(rows), follows


_LETTERED = re.compile(r"^([A-H])\.\s+(?=(?:Antwoord|Replie|Vragen|Réponse|Réplique|Question))")  # "B. Antwoorden van de minister", a subdivision of a part
_DISCUSSION_TITLE = re.compile(r"\b(?:bespreking|discussion)\b", re.IGNORECASE)


def _lettered_discussions(blocks: list, parts: list) -> list:
    """Some reports print the article-by-article replies inside the general discussion, under a lettered subdivision of it.
    Such a subdivision, when it prints article headings and the next lettered heading closes it, is a part of its own that
    discusses the articles; the rest of the general discussion stays what it was."""
    out = []
    for part in parts:
        if part.kind != OTHER or not _DISCUSSION_TITLE.search(part.title):
            out.append(part)
            continue
        marks = []
        for index in range(part.start, part.end + 1):
            printed = _printed(blocks[index])
            found = _LETTERED.match(printed) if len(printed) <= HEADING_MAX else None
            if found:
                marks.append((index, found.group(1), printed))
        at, n = part.start, 0
        while n < len(marks):
            first, letter, title = marks[n]
            titles, m = [title], n + 1
            while m < len(marks) and marks[m][1] == letter and marks[m][0] - marks[m - 1][0] <= SAME_HEADING_WITHIN:
                titles.append(marks[m][2])  # the same heading in the other language
                m += 1
            if m < len(marks) and any(heading_lines(blocks[i], dotted=True) for i in range(first, marks[m][0])):
                if first > at:
                    out.append(replace(part, start=at, end=first - 1))
                out.append(Part(ARTICLES, " / ".join(titles), first, end=marks[m][0] - 1, headings=[first]))
                at = marks[m][0]
            n = m
        if at <= part.end:
            out.append(replace(part, start=at))
    return out


def read_report(blocks: list) -> Reading:
    """blocks: the body blocks of a report in reading order (objects with page, language, text)."""
    out = Reading()
    cover = [_printed(b) for b in blocks if b.page <= COVER_PAGES]
    for line in cover:
        if _REPORT_WORD.match(line) and len(line) <= 300:
            found = [name for name, pattern in _READING if pattern.search(line)]
            if len(found) == 1 and out.reading in ("", found[0]):
                out.reading, out.reading_printed = found[0], out.reading_printed or line
            elif found and (len(found) > 1 or out.reading != found[0]):
                out.notes.append(("reading", "the first page names more than one reading; none is taken", None))
                out.reading = out.reading_printed = ""
                break
    body = [i for i, b in enumerate(blocks) if b.page > COVER_PAGES]
    if not body:
        out.notes.append(("no-text", "the report has no text after its first page (a report that refers to another report is one page)", None))
        return out
    stop = next((i for i in body if _SIGNED.match(_printed(blocks[i])) or _BEHIND.match(_printed(blocks[i]))), len(blocks))
    heading_rows: dict[int, int] = {}
    for index in body:
        if index >= stop:
            break
        heading = part_heading(blocks[index])
        if heading is None:
            continue
        kind, numeral, title, heading_rows[index], follows = heading
        current = out.parts[-1] if out.parts else None
        if current is not None and index - current.headings[-1] <= SAME_HEADING_WITHIN and (
                numeral == current.numeral if numeral and current.numeral else current.kind == kind):
            # The Dutch and the French heading of one part. Where one is misspelled and only the other is recognised,
            # the recognised one says what the part is.
            current.headings.append(index)
            current.title += " / " + title
            current.kind = min(current.kind, kind, key=(ARTICLES, VOTES, OTHER).index)
            current.follows = current.kind == ARTICLES or (current.follows and follows)
            continue
        out.parts.append(Part(kind, title, index, headings=[index], numeral=numeral, follows=follows))
    for part, following in zip(out.parts, out.parts[1:] + [None]):
        part.end = (following.start if following is not None else stop) - 1
    out.parts = _lettered_discussions(blocks, out.parts)
    behind = sum(len(heading_lines(blocks[i], dotted=True)) for i in range(stop, len(blocks)))
    if behind:
        out.notes.append(("behind", f"{behind} article heading(s) stand behind the signature of the report, in an annex or a note; what is printed under them was not read",
                          stop if stop < len(blocks) else None))
    if stop == len(blocks):
        out.notes.append(("unsigned", "no signature of the rapporteur and no annex heading was found: the last part runs to the end of the document", None))
    inside = {i for part in out.parts if part.kind in (ARTICLES, VOTES) for i in range(part.start, part.end + 1)}
    eaten: set = set()
    loose = [vote for i in body if i < stop and i not in inside for vote in block_votes(blocks, i, stop, eaten, heading_rows.get(i, 0), strict=True)]
    first_part = out.parts[0].start if out.parts else stop
    if loose and loose[0].block < first_part:
        out.parts.insert(0, Part(OTHER, "", body[0], end=first_part - 1))
    out.votes += [(next(n for n, part in enumerate(out.parts) if part.start <= vote.block <= part.end), None, vote) for vote in loose]
    discussed = [n for n, part in enumerate(out.parts) if part.kind in (ARTICLES, VOTES)]
    if not discussed:
        outside = sum(len(heading_lines(blocks[i], dotted=True)) for i in body if i < stop)
        if outside:
            out.refused = (f"no part of the report is headed as the article-by-article discussion or as the votes, and {outside} article heading(s) stand in it: "
                           "what is printed under them was not read")
        else:
            out.notes.append(("no-discussion", "no part of the report is headed as the article-by-article discussion or as the votes, and it prints no article heading", None))
        return out
    for n in discussed:
        part = out.parts[n]
        found: list[Found] = find_passages(blocks, part.start, part.end, dotted=True)
        first = len(out.passages)
        out.passages += [(n, passage) for passage in found]
        for index in range(part.start, part.end + 1):
            for vote in block_votes(blocks, index, stop, eaten, heading_rows.get(index, 0)):
                # The passage the sentence stands in: the last one of its language that holds the block from its heading on.
                # A sentence about the text as a whole, its title or a chapter stands under no article, wherever it is printed, and
                # so does one that names an article the dotted heading of that passage does not print.
                held = None if vote.kind == TEXT else next((first + k for k in range(len(found) - 1, -1, -1)
                                                             if found[k].language in (vote.language, "und") and _holds(found[k], index, vote.line)), None)
                if held is not None and _elsewhere(out.passages[held][1].heading, vote.named):
                    held = None
                out.votes.append((n, held, vote))
    outside = sum(len(heading_lines(blocks[i], dotted=True)) for i in body if i < stop and i not in inside)
    if outside:
        out.notes.append(("outside", f"{outside} article heading(s) stand outside the article-by-article discussion and the votes; what is printed under them was not read", None))
    out.votes.sort(key=lambda held: (held[2].block, held[2].line))  # the order of the document
    if not out.passages and any(out.parts[n].follows for n in discussed):
        out.notes.append(("no-passage", "the part headed as the discussion of the articles or as the votes prints no article heading", None))
    return out
