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
  article headings, if it prints any, follow no text the report names;
* inside the discussion and the voting parts: the passages an article heading opens (legislation.passages), each tied
  to the article numbers its heading prints and to nothing else;
* in those same parts: the sentences that state a vote ("Artikel 5 wordt eenparig aangenomen.", "Verzoek 3 wordt
  eenparig aangenomen.", "L'article 5 est adopté à l'unanimité."). A sentence is kept as printed, with the block it
  stands in. No outcome is derived from it: the record is the sentence, never a status of an article or an amendment.
  It is filed under the passage it is printed in, except when it names articles and the dotted heading of that passage
  prints none of them;
* outside those parts: only a sentence that prints a result of the vote (unanimity, a count, a vote by name) or a
  withdrawal of numbered amendments, and that is not quoted. A sentence of the discussion that speaks of adopting or
  rejecting something is no vote of the committee.

The discussion ends where the report is signed ("De rapporteur, ...", "Le rapporteur, ...") or where an annex or a
note of the legal service starts; article headings printed there are counted and not read.

Pure: blocks in, positions out. Deterministic, standard library only, no language model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .passages import (ARTICLE_NUMBER, DIVISION, Found, Heading, article_key, find_passages, heading_lines, is_dotted, number_order,
                       read_heading)

REPORTS_VERSION = "reports-0.3"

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
                            r"aanvullen|bevat|bevatten|beoogt|beogen|wenst|wensen)\b)[^.]*?(?=,?\s*\b(?:wordt|worden|werd|werden)\b)", re.IGNORECASE),
        clause=re.compile(r"\b(?:dat|die|waarbij|waarin|omdat|zodat)\b", re.IGNORECASE),
        hedge=re.compile(r"\b(?:zou|zouden|moet|moeten|kan|kunnen|kon|konden|mag|mogen|zal|zullen|dient|dienen|hoeft|indien|ingeval|wanneer|tenzij|bepaalt)\b",
                         re.IGNORECASE),
        by_before=re.compile(r"(?!)"), noun_after=re.compile(r"\s+(?:amendement(?:en)?|tekst(?:en)?|wet(?:ten)?|resoluties?|op \d)\b", re.IGNORECASE)),
    "fr": _Grammar(
        pronoun=re.compile(r"^(?:Il|Elle|Ils|Elles|Celui-ci|Celle-ci|Ceux-ci|Celles-ci)\s+(?=(?:est|sont|a été|ont été)\s)"),
        thing_first=re.compile(rf"^(?:{_LINK_FR}\s*,?\s+)?{_LABEL}(?P<thing>{_THING_FR}.*?)(?=\b(?:est|sont|a été|ont été)\b)", re.IGNORECASE),
        verb_first=re.compile(r"(?!)"),
        verb=re.compile(r"\b(?:est|sont|a été|ont été)\b", re.IGNORECASE), past=("a été", "ont été"),
        result=re.compile(r"\b(?:adopt|rejet|retir|approuv)(?:é|ée|és|ées)(?![\w-])", re.IGNORECASE),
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
_NUMBERED = re.compile(r"amendement(?:en|s)?\s*(?:nrs?\.?|nos?|n°)?\s*\d", re.IGNORECASE)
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


def read_vote(sentence: str, language: str) -> str | None:
    """What the sentence names first (see VOTE_KINDS) when it prints a vote of the committee; None when it prints
    none. Nothing about the result is read: the record of a vote is the sentence."""
    grammar = _GRAMMARS.get(language)
    if grammar is None or len(sentence) > SENTENCE_MAX:
        return None
    if _STATED[language].match(sentence) and of_record(sentence):
        return ARTICLE if _NAMES[1][1].search(_NOT_NAMED.sub(" ", sentence)) and not _ADVICE_WORD.search(sentence) else TEXT
    bare = _ASIDE.sub(" ", _QUOTED.sub(" ", sentence))
    if (relative := grammar.relative.search(bare)) and _NAMES[0][1].search(bare, 0, relative.start()):
        bare = bare[:relative.start()] + bare[relative.end():]
    pronoun = grammar.pronoun.match(bare)
    found = pronoun or grammar.thing_first.match(bare) or grammar.verb_first.match(bare)
    if found is None and sentence.startswith(("“", "«", "\"")) and of_record(sentence):
        found = _QUOTED_SUBJECT.match(bare)  # "“<the title of a heading>”, wordt aangenomen met 15 stemmen"
    if found is None:
        return None
    result = grammar.result.search(bare, found.end())
    if result is None:
        return None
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
    return bool(_FORMULA.search(sentence) or (_WITHDRAWN.search(sentence) and _NUMBERED.search(sentence)))


def _quoted(before: str) -> bool:
    """A quotation opened before this place and not closed: what follows is what another document says."""
    return before.count("“") + before.count("«") > before.count("”") + before.count("»")


def block_votes(index: int, block, heading_rows: int = 0, strict: bool = False) -> list[Vote]:
    """The vote sentences of one block, read stretch by stretch: the lines before its first article heading, and the
    lines after each one up to the next. No sentence runs across a heading, and a heading is no part of a sentence:
    neither an article heading nor the heading of a part of the report (on the block's first heading_rows lines). A
    block of undetermined language is read in Dutch, then in French. strict, for a block outside the voting parts: only
    sentences of record (of_record), and none inside a quotation that is still open."""
    languages = (block.language,) if block.language in _GRAMMARS else ("nl", "fr") if block.language == "und" else ()
    if not languages:
        return []
    rows = [line.strip() for line in block.text.split("\n") if line.strip()]
    cuts = [n for n, _ in heading_lines(block, dotted=True)]
    out = []
    for start, end in zip([0] + [n + 1 for n in cuts], cuts + [len(rows)]):
        start = max(start, heading_rows)
        if start >= end:
            continue
        stretch, position = one_line(rows[start:end]), 0
        for sentence in sentences(stretch):
            position = stretch.index(sentence, position)
            whole = _BROKEN_WORD.sub("", sentence)  # read with the broken words made whole
            if strict and (not of_record(whole) or _quoted(stretch[:position])):
                continue
            read = next(((language, kind) for language in languages if (kind := read_vote(whole, language)) is not None), None)
            if read is not None:
                out.append(Vote(index, read[0], sentence.replace(_BROKEN, ""), read[1], start, named_articles(whole)))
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
    behind = sum(len(heading_lines(blocks[i], dotted=True)) for i in range(stop, len(blocks)))
    if behind:
        out.notes.append(("behind", f"{behind} article heading(s) stand behind the signature of the report, in an annex or a note; what is printed under them was not read",
                          stop if stop < len(blocks) else None))
    if stop == len(blocks):
        out.notes.append(("unsigned", "no signature of the rapporteur and no annex heading was found: the last part runs to the end of the document", None))
    inside = {i for part in out.parts if part.kind in (ARTICLES, VOTES) for i in range(part.start, part.end + 1)}
    loose = [vote for i in body if i < stop and i not in inside for vote in block_votes(i, blocks[i], heading_rows.get(i, 0), strict=True)]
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
            for vote in block_votes(index, blocks[index], heading_rows.get(index, 0)):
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
