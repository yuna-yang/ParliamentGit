"""Read the individual amendments printed on an amendment sheet from its text blocks.

A Chamber amendment sheet prints each amendment in two columns, one per language (French left and Dutch right in
legislature 55, Dutch left and French right in legislature 56):

    Nr. 2 van de heer Loones              N° 2 de M. Loones
    (subamendement op amendement nr. 1)   (sous-amendement à l'amendement n° 1)
    Art. 3/1 (nieuw)                      Art. 3/1 (nouveau)
    Een artikel 3/1 invoegen, luidende:   Insérer un article 3/1, rédigé comme suit:
    “Art. 3/1. ...”                       “Art. 3/1. ...”
    VERANTWOORDING                        JUSTIFICATION
    ...                                   ...
                Sander Loones (N-VA)

The reader is a state machine over those printed markers, one per column of the page: number line, lines in brackets
under it, target, instruction and proposed wording, justification, signatures. A paragraph of the PDF may hold one of
these or several of them on successive lines, so the markers are looked for line by line. Which language a column
holds is told by its running text, never by its position, and by its number line only when the text does not tell: a
number line may be printed in the other language ("N° 99 de M. De Witte" over Dutch text on 56K1405010).

Rule: nothing is guessed. An amendment whose markers do not come in that order, or that holds something the reader
cannot place (neither a target line it knows nor an instruction that names the provision under the heading, a table, a
line across both columns, a heading in one language only, a line in capitals, a second target or justification heading
after its justification began, a last line that reads like a signature the reader does not know), is returned as not
read, with the reasons, and keeps only its heading, and the names under it when nothing that was not read puts them in
doubt. Where quotation marks are misprinted, the proposed wording is told
from the instruction by the column beside it, which holds the same paragraphs in the other language. Lines before the first heading that read like an amendment are reported on the sheet. Pure: block records in, records out.
Nothing is inferred about support or outcome; a "(retiré)" / "(ingetrokken)" marker is recorded as printed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .pdftext import NOT_TEXT, TEXT_ROLES

# 0.2: line-by-line state machine per column; bracket lines, sub-amendments, more target forms; not-read reasons.
# 0.3: nothing unknown is taken into a justification (capitals, a second target or justification heading); a minister's
#      name in a paragraph of its own and a signature with a stray mark are signatures; a heading met twice also fails
#      the amendment it cut; lines before the first heading that read like an amendment are reported.
# 0.4: every name line that closes a paragraph is a signature, whatever their number; a misprinted bracket or an elided
#      name ("Roberto d’Amico") does not end the names above it; the last words of a sentence that end on a bracket are no
#      signature; names between a heading and its target sign that amendment; a sentence that opens
#      with "De minister" is no signature.
# 0.5: a heading may lack its preposition or stand in the other language; the language of a column comes from its running
#      text; a lower-case "nr. 6 van" is a citation; two columns that number an amendment differently are told apart
#      from a heading met twice; a German third column is left out, with a note.
# 0.6: more forms of a target ("Punt 1", "Verzoeken 5 en 6", "A: Art. 2/1", "Art.203"), and an instruction directly under
#      the heading of an amendment that prints none; wording is told from instruction by both columns together, so that a
#      misprinted quotation mark no longer decides; an instruction that announces wording must have some.
# 0.8: a paragraph has the same role in both languages, also where one prints the quoted words on a line of their own; a note
#      at the foot of the page is one in both; a table begins at its header row and takes all its cells; the notes say what
#      was left out, with its first words, and name every document of an annex.
# 0.9: an amendment whose wording is not read keeps the names that sign it, when the reason leaves no doubt about them; the
#      order "Apporter les modifications suivantes:" directly under a heading needs no target line, as its points name theirs.
# 0.10: the numbers of notes that stand in a column of their own stand before the line they are level with, or alone.
PARSER_VERSION = "amendments-0.10"
MID = 297.5  # points: the middle of an A4 page, between the two columns
MARGIN = 8.0  # a block may reach this far over the middle and still belong to one column

# "Nr. 12 van ..." / "N° 12 de ..."; the sheets also print "N 12 de", "Nr° 12 de" and "Nr. 6. van". A capital N, a number,
# and then who tables it: behind a preposition, or by a title ("Nr. 1 mevrouw Pas"), or a name with "et consorts". In
# lower case it is a citation: "nr. 6 van mevrouw Van den Bosch, dat ..." (56K0251006), "nr. 20 van 20 juli 1970".
_HEAD = re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*(\d+)(\.?)\s+(\S.*)$")
_BY_TITLE = (  # looked for before the preposition: "Nr. 10 de heren Vereeck en Vermeersch"
    ("nl", re.compile(r"^((?:de\s+(?:heer|heren|dames|regering)|mevrouw|mevr\.|dhr\.)(?=\s|$).*)$", re.I)),
    ("fr", re.compile(r"^((?:MM?\.|Mmes?(?=\s)|le\s+gouvernement(?=\s|$)).*)$", re.I)),
)
# With a capital it is a preposition only before a title ("N° 10 De Mme Merckx"): otherwise it begins a name ("De Smet").
_TITLE_NEXT = r"(?=(?i:de\s+(?:heer|heren|dames|regering)|mevrouw|mevr\.|dhr\.|mm?\.|mmes?|gouvernement)(?:\s|$))"
_BY_PREPOSITION = (
    ("nl", re.compile(rf"^(?:(?:van|VAN)\s+(?!\d)|(?i:van)\s+{_TITLE_NEXT})(\S.*)$")),
    ("fr", re.compile(rf"^(?:(?:des?|du|DES?|DU)\s+(?!\d)|(?i:des?|du)\s+{_TITLE_NEXT}|[dD][’'](?!\d))(\S.*)$")),
)
_BY_NAME = (("fr", re.compile(r"^([A-ZÀ-Ý][a-zà-ÿ].* et consorts)$")), ("nl", re.compile(r"^([A-ZÀ-Ý][a-zà-ÿ].* (?:c\.s\.|en consorten))$")))
_HEAD_LIKE = re.compile(r"^N(?:[rR]\.?)?\s?[°ºo]?\s*\d+\.?\s+(?i:van|von|des?|du|d[’'])\s*(?!\d)\S")
_NUMBERED = re.compile(r"^N(?:[rR]|\s?[°ºo])\.?\s*\d+\b(?![./]\d)")  # "Nr. 2 vn de heer Tester": looser still, for what stands behind the names
_AMENDMENT = re.compile(r"^(?:sub|sous-)?amendement\s+n(?:r\.?|\s?[°ºo])\s*\d+", re.I)
_MARKER = re.compile(r"\(([^()]{3,40})\)\s*$")
_WITHDRAWN = ("retiré", "retirés", "retirée", "retrait", "ingetrokken")  # in either column: a heading may stand in the other language
_SUB = re.compile(r"(?:subamendement|sous-amendement)", re.I)
_SUB_OF = re.compile(r"amendement\s+n(?:r\.?|\s?[°ºo])\s*(\d+)", re.I)
_WHY = re.compile(r"^[A-Z]{8,} ?\([^()]*\)?$")  # "VERANTWOORDING (amendementen nrs. 1 tot 3)"
_JUSTIFICATION = {"fr": ("JUSTIFICATION", "REMARQUE"), "nl": ("VERANTWOORDING", "TOELICHTING")}
# The provision an amendment is about, as the sheets name it. A form that is not here is not guessed at.
_NEW_WORD = r"\((?:nieuw|nieuwe|nouveau|nouveaux|nouvelle|nouvelles)\)"
_TARGET = re.compile(
    r"^(?:[A-Z][:.)]\s?|\d{1,2}/\s)?"  # "A: Art. 2/1 (nieuw)", "A) Art. 24", "1/ Art. 15": the first part of an amendment in parts
    r"(?:Art\s?\.?\s?(?=\d)|(?:Art\.|Artikel(?:en)?|Articles?|Enig artikel|Article unique|Opschrift|(?:L[’'])?Intitulé|Hoofdstuk|Chapitre|Titel|Titre|"
    r"Afdeling|Section|Onderafdeling|Sous-section|Boek|Livre|Deel|Partie|Bijlagen?|Annexes?|Considerans(?:en)?|Considérants?|(?:Enig )?Verzoek(?:en)?|"
    r"Demandes?|Demande unique|Verklaring(?:en)?|Déclarations?|Punt(?:en)?|Points?|Litt?era|Beschikkend gedeelte|Dispositif|Addendum|"
    rf"Tabel(?:len)?|Tableaux?)(?=[\s.,]|$)|\d[\w./]*\s?{_NEW_WORD}$)", re.I)
_CHANGES = re.compile(r"(?:wijziging(?:en)? (?:aanbrengen|aan te brengen)|modifications? suivantes?) ?:$", re.I)
_ITEM = re.compile(r"^((?:[a-z]|ii|iii|iv)\)|\d{1,3}°)(?=\s)")
_LEAD = re.compile(r"^(?:[-—–•]\s*|\d{1,3}°(?:/\d+)?\s*|\d{1,3}[.)]\s*|[a-z]{1,4}\)\s*|[A-Z][.:)]\s*)+")
_ORDER_FR = re.compile(r"(?:^|[,:] ?|^[^,]{1,60} )(?:remplacer|insérer|supprimer|apporter|retirer|compléter|ajouter|adapter|modifier|réduire|diminuer|augmenter|"
                       r"déplacer|abroger|renuméroter|rétablir)\b", re.I)
_PART_LETTER = re.compile(r"^[A-Z][:.)]?$")  # "A." alone above the target (56K0135002)
# A sentence that says what to do with the text, as the sheets word it: an infinitive ("vervangen", "remplacer"). The
# wording of a law says it otherwise ("worden vervangen", "sont remplacés").
_DOES = {
    "nl": re.compile(r"\b(?:vervangen|invoegen|in te voegen|weglaten|aanbrengen|intrekken|schrappen|toevoegen|aanvullen|aanpassen|aan te passen|wijzigen|"
                     r"verminderen|verlagen|verhogen|verplaatsen|opheffen|vernummeren|herstellen|doen vervallen|"
                     r"worden (?:\S+ ){0,40}(?:vervangen|ingevoegd|weggelaten|aangebracht|geschrapt|toegevoegd))\b", re.I | re.S),
    "fr": re.compile(r"\b(?:remplacer|insérer|supprimer|apporter|retirer|compléter|ajouter|adapter|modifier|réduire|diminuer|augmenter|déplacer|abroger|"
                     r"renuméroter|rétablir)\b", re.I),
}
# An instruction that points at a part of an article ("het eerste lid", "cet article") without naming the article: under a
# heading without a target line it does not say what it is about.
_PART_OF = re.compile(r"\b(?:lid|leden|paragraaf|paragrafen|alinéas?|paragraphes?|(?:dit|het voorgestelde) artikel|(?:cet|l[’']) ?article(?: proposé)?(?! \d))\b|§", re.I)
_NAMES = re.compile(r"\bart(?:\.|ikel(?:en)?|icles?)\s*\d|\bamend\w+\s+n(?:rs?\.?|[°ºo]s?)\s*\d|\b(?:tabel(?:len)?|tableaux?|litt?era|verzoek(?:en)?|demandes?|"
                    r"considerans(?:en)?|considérants?|hoofdstuk|chapitre|titel|titre|bijlagen?|annexes?|opschrift|intitulé|begroting|budget)\b", re.I)
_LIST_OF_CHANGES = re.compile(r"(?:De volgende wijzigingen aanbrengen|Apporter les modifications suivantes) ?:")
_CHANGE, _LETTERED = re.compile(r"\d{1,2}\s?[°.)]+(?=\s|[a-zà-ÿ])"), re.compile(r"[a-zA-Z]\s?[.)]+(?=\s)")  # the number of a change of such a list
# What a change of such a list may name: a provision, a point of a resolution, a line of a budget table (56K1280045 no. 84).
_CHANGED = re.compile(_NAMES.pattern + r"|\b(?:punt(?:en)?|points?|overweging(?:en)?|afdeling(?:en)?|sections?)\s+\w|\b(?:basisallocaties?|allocations? de base)\b", re.I)
# Why an amendment is not read, where the reason is its wording alone and leaves no doubt about which names sign it. Any other
# reason (a name that could not be read, words of another amendment that may stand under it) leaves it without names.
_NAMES_KNOWN = frozenset({"attached", "capitals", "empty", "quote", "table", "target", "unsaid", "wide", "withdrawn"})
# What may be the heading of an amendment in a form no pattern of a heading allows ("Nr. 2van ...", "Nr. 2/1 van ...",
# "Amendement 2 de M. ...", "Sous amendement n° 2 de ...").
_LOOSE_HEADING = re.compile(r"(?:(?:sub|sous)?[ -]?amendement(?:\s+N(?:r|\s?[°ºo])?[.°ºo]*)?|N(?:r|\s?[°ºo])?[.°ºo]*)\s*\d+\s*(?:(?:/\s*\d+|bis|ter|quater)\s*)?(?:v[a-z]{0,2}|d[a-z’']{0,2})\b", re.I)
# A line that ends on what may be a party's label: in brackets behind any words, or behind a mark when the words are all of a
# name ("Bob Probe – MR"; not "Sectie 14 – FOD Buitenlandse zaken, Buitenlandse" in the budget of 56K1470003).
_LABELLED_NAME = re.compile(r"^(?:\d+ )?(?:(?:[A-ZÀ-Ý][\w’'-]*\.?|van|der|den|de|du|von|d[’']\w+) ){1,5}?[A-ZÀ-Ý][\w’'-]*\s?(?:[–-]\s|,\s?)[A-ZÀ-Ý][\w&+’-]{1,12}(?: [A-ZÀ-Ý]\w+)?\W*$")
_LABELLED = re.compile(r"[^\W\d_]\)?\s?\((?=[^()]*[A-ZÀ-Ý])[^()\d]{2,20}\)\W*$|" + _LABELLED_NAME.pattern)
# What begins on a page behind the names and opens like this is annexed to the amendment ("Annexe 2 Tableau visé à l’article 3").
_ANNEXED = re.compile(r"(?:advies|avis|bijlagen?|annexes?|tabel|tableau|vergelijkende tabel)\b", re.I)
NO_LETTERS = "\ufffd"  # stands for a passage that could not be read: it may hold anything
MAY_SIGN_MAX = 70  # characters of a line that may hold a name or two
_ABOUT_ITSELF = re.compile(r"(?:(?:Met|Door|Via|Par|Avec) )?(?:Dit|Deze|Het|Cet|Cette|Ces|Le|L[’']) ?(?:voorliggende?|présente?)? ?(?:sub|sous-)?amend"
                           r"|(?:De|Les) (?:indieners?|auteurs?)\b|(?:Wij|We|Nous)\b", re.I)  # a justification
_PART = re.compile(r"^(?:([A-Z])[:.)]\s?|(\d{1,2})/\s)(?=\S)")
# A proposal annexed to an amendment (56K1480002): "Bijlage bij amendement nr. 2" opens a part of its own. Its text stands
# under VOORSTEL; the amendment's own justification follows that, and may be preceded by its last numbered change.
_ANNEX = re.compile(r"^(?:Bijlagen? bij (?:het )?amendement nr\.?|Annexes? à l[’']amendement n\s?[°ºo])\s*(\d+)$", re.I)
_ANNEX_TO_ALL = re.compile(r"^(?:Bijlagen? bij het geheel van de amendementen|Annexes? à l[’']ensemble des amendements)$", re.I)
# An instruction whose wording is the annex behind the names (56K0651002).
_ATTACHED = re.compile(r"\b(?:bijlagen?|gevoegde?|annexe?s?|annexée?s?|jointe?s?)\W+(?:\w+\W+){0,3}(?:dit|huidige?|présent)\s+(?:sous-|sub)?amend|\bbij\s+dit\s+amendement\s+(?:\w+\s+)?gevoegde?\b|"
                       r"\b(?:bij|hierbij\s+ge|als\s+bijlage\s+ge)(?:ge)?voegde?\b|\bci-(?:jointe?s?|annexée?s?|après\s+annexée?s?)\b", re.I)
_PROPOSAL = ("VOORSTEL", "PROPOSITION")
# Words that only one of the two languages has: they tell to which a line of a paragraph across both columns belongs.
_ONLY = {
    "nl": frozenset("het een van voor in op te is aan bij met wordt worden dit zie dat er niet naar ook hoe tot door".split()),
    "fr": frozenset("le la les des du et pour dans au aux est à avec par ce cet cette voir que il ne sur une qui sont l d s n un".split()),
}
LEVEL = 8  # a number stands level with a line when their tops differ by at most this part of a line (0.01 at most on the sheets of legislature 56)
NOTE_STEP, NOTE_STEP_OFF = 9.6, 0.3  # points from line to line of a note; 9.60 to 9.63 on every sheet of legislature 56
SMALL_LINES, SMALL_LINE = 9.5, 8.6  # points a line takes at most in a note, and a line that stands alone
PROSE_MIN = 20  # characters; a paragraph this long that ends a sentence is no cell of a table
CAPITALS_MIN = 8  # letters; a shorter line in capitals ("§ 2", "II") is not a heading
TARGET_LINES_MAX = 240  # characters; a target over several lines, as a list of articles is
TARGET_MAX = 120  # characters; a longer line that opens with one of these words is a sentence, not a target
_TITLES = re.compile(r"^(MM\.|MMES|MME|M\.|DE HEREN|DE DAMES|DE HEER|MEVROUW|MEVR\.|DHR\.)\s+", re.I)
_NOBODY = re.compile(r"^(de regering|du gouvernement|le gouvernement|gouvernement|regering)$", re.I)
# A signature line: "Sander Loones (N-VA)". Every word of the name is capitalised or a particle, so that the last line
# of a justification that ends on a bracket ("... rechtgezet (zie supra)") is not taken for one.
_NAME_WORD = r"(?:[A-ZÀ-Ý][\w’'\-]*\.?|de|den|der|van|von|le|la|du|des|d[’']|ter|ten|te|el|al|di|da|dos|[’']t)"
# After the bracket the PDF text may hold a stray mark ("(Ecolo-Groen)#" on 56K0034003); the line is kept as extracted. A
# mark that ends a sentence is not a stray one: "Geneeskunde van België (KAGB)." closes a justification (56K0674004).
_STRAY = r"[^\w\s().,;:!?”»\"]{0,2}"
_NAME_LINE = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,6}} \([^()\d\n]{{1,30}}\){_STRAY}$")
# The same line misprinted: a bracket that is missing, doubled or not set apart ("Goffin MR)", "Dermagne (PS))",
# "Vanrobaeys(Vooruit)"), a mark before the name, or an elided name ("d’Amico"). It is a signature only when its label is
# one the sheet prints correctly elsewhere, or when it stands between two name lines (_signs).
_LOOSE_WORD = rf"(?:{_NAME_WORD}|[dD][’'][A-ZÀ-Ý][\w’'\-]*)"
_LOOSE_NAME = re.compile(rf"^[^\w\s()]?(?P<name>[A-ZÀ-Ý][\w’'\-]*\.?(?: {_LOOSE_WORD}){{1,6}})\s*\((?P<label>[^()\d]{{1,30}})\)*{_STRAY}$")
_NO_OPENING = re.compile(rf"^[^\w\s()]?(?P<words>[A-ZÀ-Ý][^()\d]{{3,80}})\)+{_STRAY}$")
_LOOSE_WORDS = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_LOOSE_WORD}){{1,6}}$")
_BARE_NAME = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,5}}$")  # "Ann Example": a signature only under a minister's title
_ALMOST_SIGNED = re.compile(rf"^[A-ZÀ-Ý][\w’'\-]*\.?(?: {_NAME_WORD}){{1,6}} \([^()\n]{{1,30}}\)\W*$")
_MINISTER = re.compile(r"^(De|La|Le)\s+(eerste\s+minister|premi[eè]re?\s+ministre|vice-|minister|ministre|staatssecretaris|secr[ée]taire\s+d[’']\s?[ÉE]tat)", re.I)
_SENTENCE_END = (".", ":", ";", "?", "!", "…", "”", "»", "\"", ")")
TITLE_MAX_LINES = 8  # a minister's title in a paragraph of its own
TITLE_MAX = 100  # characters; "De minister van Asiel en Migratie," is a line of its own
# A target line standing alone, in the two forms that are not found inside a sentence: an article with its number, and
# any provision marked as new. Before the first heading either is the sign of an amendment. Inside a justification a
# provision marked as new is one too; an article alone is not, since a justification may comment article by article
# ("Art. 134/1" over "Dit artikel ..." on 56K0963003), unless quoted wording follows it as it does in an amendment.
CITED_REACH = 3  # lines: a second line of names and a line in brackets may stand between a heading and its target
ARTICLE_REACH = 2  # paragraphs after an article line in which wording in quotation marks makes it a target
_ARTICLE_ALONE = re.compile(r"^(?:Art\.|Artikel(?:en)?|Articles?)\s*\d[\w./\-]*(?:\s+(?:tot(?:\s+en\s+met)?|à|en|et)\s+\d[\w./\-]*)?(?:\s*\([^()]{1,20}\))?$")
_NEW = re.compile(rf"{_NEW_WORD}$")
_QUOTE_OPEN = ("“", "\"", "«")
_CLOSES = re.compile(r"[”»\"’][\s.;,)]*$")  # a paragraph that ends on a closing mark
_MARKED = re.compile(r"^[“”«»\"„]")  # a paragraph that begins with a quotation mark, whichever way it is turned
# An instruction that says wording follows ("vervangen als volgt:"), not one that says changes follow ("de volgende wijzigingen").
_ANNOUNCES = re.compile(r"(?:(?<!wijzigen )(?<!aanpassen )als volgt|(?<!wijziging aanbrengen, )(?<!wijzigingen aanbrengen, )luidende?|luidt|ce qui suit|(?:rédigée?s?|libellée?s?) comme suit)\s*:$", re.I)
# What opens a document, or a part of one, among the annexes behind the names.
_DOCUMENT_TITLE = re.compile(r"(?:ADVIES|AVIS|BIJLAGEN?|ANNEXES?|TABEL|TABLEAU)(?![A-Z])|(?:Advies|Avis|Bijlagen?|Annexes?|Vergelijkende tabel|Tableau comparatif|Tabel|Tableau)"
                             r"(?:\s*(?:$|[:–-]|n[r°]|\d+\W*$)|[\u0370-\uffff])")  # the last: a colon in a font that gives another letter (56K1243003)
_RUN_ON = re.compile(r":\s+(?=[“«\"])")  # words quoted behind a colon
_NOTE = re.compile(r"^(\d{1,3}) [^\W\d_]")
_NOTE_TEXT = re.compile(r"^\d{1,3} \S")
_NOTE_MARK = re.compile(r"^(?:\d{1,3}|\(\d{1,3}\)|\*{1,3})$")
LANGUAGE_NAMES = {"fr": "French", "nl": "Dutch"}


@dataclass
class PartRec:
    language: str
    role: str  # heading | marker | target | instruction | proposed | annex | justification | footnote
    text: str
    anchor: str


@dataclass
class Issue:
    key: str
    message: str
    anchor: str = ""


@dataclass
class AmendmentRec:
    number: int
    sponsors_printed: dict = field(default_factory=dict)  # language -> "de heer Loones"
    withdrawn_printed: dict = field(default_factory=dict)  # language -> "(ingetrokken)"
    sub_of: dict = field(default_factory=dict)  # language -> number of the amendment this one amends, as printed
    signatures: list = field(default_factory=list)  # [(text, anchor)]
    parts: list = field(default_factory=list)
    problems: list = field(default_factory=list)  # [Issue]: why this amendment is not read
    notes: list = field(default_factory=list)  # [Issue]: how a misprint of the sheet was settled, or what was left out; the amendment is read

    def text(self, language: str, role: str) -> str:
        return "\n\n".join(p.text for p in self.parts if p.language == language and p.role == role)

    @property
    def not_read(self) -> str:
        """Why the amendment could not be read, "" when it was."""
        return "; ".join(dict.fromkeys(i.message for i in self.problems))

    @property
    def parent(self) -> int | None:
        numbers = set(self.sub_of.values())
        return numbers.pop() if len(numbers) == 1 else None


@dataclass
class SheetRec:
    amendments: list = field(default_factory=list)
    notes: list = field(default_factory=list)  # [Issue] about the sheet as a whole
    refused: str = ""  # why nothing could be read from the sheet

    @property
    def issues(self) -> list:
        return [i for a in self.amendments for i in a.problems] + self.left_out + self.notes

    @property
    def left_out(self) -> list:
        """What the sheet prints with the amendments that were read, and was not read: tables and annexes."""
        return [n for n in self.settled if n.key.startswith(("table-", "annex-"))]

    @property
    def settled(self) -> list:
        """Of the amendments that were read, how a misprint of the sheet was settled, which is no issue, and what was left out."""
        return [n for a in self.amendments if not a.problems for n in a.notes]

    @property
    def state(self) -> str:
        """full: every amendment read; part: some; refused: none."""
        read = sum(1 for a in self.amendments if not a.problems)
        if not read:
            return "refused"
        return "full" if read == len(self.amendments) and not self.notes and not self.left_out else "part"


def sponsor_names(printed: str) -> list[str]:
    """'MM. Loones et De Roover' -> ['Loones', 'De Roover']. 'et consorts' / 'c.s.' is dropped (it names nobody), and
    so is the government ('de regering', 'du gouvernement')."""
    text = " ".join(printed.split())
    if _NOBODY.match(text):
        return []
    text = _TITLES.sub("", text)
    text = re.sub(r"\s+(et consorts|c\.s\.|cs\.)$", "", text, flags=re.I)
    names = re.split(r"\s*,\s*|\s+(?:et|en)\s+", text)
    return [_TITLES.sub("", n).strip() for n in names if _TITLES.sub("", n).strip()]


def _capitals(line: str) -> bool:
    return line == line.upper() and sum(ch.isalpha() for ch in line) >= CAPITALS_MIN


@dataclass
class _Piece:
    """The lines of one column, or the names under both, of a paragraph that the text layer gives as one across the page."""
    text: str
    column: int
    columns: int
    language: str
    whole: object

    def __getattr__(self, name):  # anchor, page, band and role are those of the paragraph
        return getattr(self.whole, name)


def _apart(b, languages: list[str], labels: frozenset) -> list:
    """The two columns of a paragraph across the page whose lines are those of the left and the right column in turn, as
    short lines side by side come out of the text layer ("VERANTWOORDING", "JUSTIFICATION", "Zie ...", "Voir ...", then the
    names). They are told apart only when the two halves are the same words ("Art. 3" twice), or when the words of
    one prove Dutch, those of the other French, and no line of either says otherwise, as it does where one column has
    more lines. [b] when they do not."""
    if b.role not in TEXT_ROLES or b.columns != 1 or not all(languages) or _side(b) != "wide":
        return [b]
    lines = [line.strip() for line in b.text.split("\n") if line.strip()]
    lines, names = lines[:(tail := _tail(lines, labels))], lines[tail:]
    if len(lines) == 1 and len(lines[0].split()) == 2 and len(set(lines[0].split())) == 1:
        lines = lines[0].split()  # "A) A)"
    if len(lines) < 2:
        return [b]
    halves = [lines[0::2], lines[1::2]]
    if halves[0] == halves[1]:
        order = [0, 1]
    else:
        def proof(line: str) -> int:
            """1 for a line that proves Dutch, -1 for one that proves French, 0 for one that proves neither."""
            head, words = line.strip(" .,;:-"), re.findall(r"[^\W\d_]+", line.casefold())
            found = (sum(w in _ONLY["nl"] for w in words) + 5 * (head in _JUSTIFICATION["nl"])
                     - sum(w in _ONLY["fr"] for w in words) - 5 * (head in _JUSTIFICATION["fr"]))
            return (found > 0) - (found < 0)
        if len(lines) % 2:  # the longer column has a line more at the end
            last = halves[0].pop()
            side = next((k for k, half in enumerate(halves) if proof(last) and proof(last) in map(proof, half)), None)
            if side is None:
                return [b]
            halves[side].append(last)
        said = [set(map(proof, half)) - {0} for half in halves]
        if (len(lines) == 2 and sorted(map(len, said)) == [0, 1] and max(map(len, lines)) <= 2 * min(map(len, lines))
                and all(line[:1].isupper() and not _ends(line) and not _TARGET.match(line) and not any(does.search(line) for does in _DOES.values()) for line in lines)):
            k = 0 if not said[0] else 1  # two titles, of which one proves its language ("Gegevensbescherming", "Protection des données")
            said[k] = {-min(said[1 - k])}
        if sorted(said, key=sum) != [{-1}, {1}] or any("\t" in line for line in lines) or _why(halves[0][-1]) != _why(halves[1][-1]):
            return [b]
        order = [0, 1] if (said[0] == {1}) == (languages[0] == "nl") else [1, 0]
    out = [_Piece("\n".join(halves[k]), side, 2, languages[side], b) for side, k in enumerate(order)]
    return out + ([_Piece("\n".join(names), 0, 1, "und", b)] if names else [])


def _names_a_party(line: str, labels: frozenset) -> bool:
    """Whether a line holds the label of a party in brackets, closed or not: it may be a signature, and is never left out."""
    return any(_label(label) in labels for label in re.findall(r"\(\s*([^()]+?)\s*(?:\)|$)", line))


def _why(line: str) -> bool:
    """Whether a line is the heading of a justification, in either language and whatever mark stands before or behind it."""
    return line.strip(" .,;:-") in _JUSTIFICATION["nl"] + _JUSTIFICATION["fr"]


def _headline(lines: list[str], i: int) -> bool:
    """Whether line i is a line in capitals that stands as a heading: the heading of a justification wherever it stands;
    any other when it opens its paragraph, or when each line above it in the paragraph is in capitals or ends a sentence,
    or when a new sentence follows it. Capitals that go on with a sentence are the name of a ministry ("Sectie 14 – FOD
    BUITENLANDSE ZAKEN," over "BUITENLANDSE HANDEL EN") or a case number (ECLI:BE:CASS:...)."""
    if not _capitals(lines[i]) or lines[i].startswith("("):
        return False
    after = lines[i + 1] if i + 1 < len(lines) else ""
    return (_why(lines[i]) or i == 0 or _ends(lines[i - 1]) or all(map(_capitals, lines[:i]))
            or bool(re.match(r"[A-ZÀ-Ý][^\W\d_]*[a-zà-ÿ]", after)) and not re.search(r"(?:[,–—-]|\b(?:EN|ET))$", lines[i]))


def _article_alone(line: str) -> bool:
    return line[:1].isupper() and len(line) <= TARGET_MAX and bool(_ARTICLE_ALONE.match(line))


def _new_target(line: str) -> bool:
    return line[:1].isupper() and len(line) <= TARGET_MAX and bool(_TARGET.match(line) and _NEW.search(line))


def _title(line: str) -> bool:
    """A minister's title on a line of its own, which the name follows: "De minister van Justitie,"."""
    return bool(_MINISTER.match(line)) and line.endswith(",") and len(line) <= TITLE_MAX


def _heading(line: str) -> tuple[str, int, str] | None:
    """(language of the wording, number, who tables it as printed) of an amendment's number line."""
    m = _HEAD.match(line)
    if m is None:
        return None
    # "Nr. 6. van de heer ..." is a heading; "Nr. 2. De Koning ..." and "Nr. 2. Mevrouw ..." are numbered sentences.
    for language, pattern in _BY_PREPOSITION if m[2] else (*_BY_TITLE, *_BY_PREPOSITION, *_BY_NAME):
        if who := pattern.match(m[3]):
            if m[2] and not re.match(_TITLE_NEXT, who[1]):
                return None
            return language, int(m[1]), " ".join(who[1].split())
    return None


def _languages(blocks) -> list[str]:
    """The language of the left and of the right column of the sheet: the one most of its text is in, "" when the text
    does not tell two languages apart. On the 804 sheets of legislature 56 the left one is Dutch, the right one French."""
    letters: list[dict] = [{}, {}]
    for b in blocks:
        if b.role in TEXT_ROLES and b.columns == 2 and b.language in LANGUAGE_NAMES:
            letters[b.column][b.language] = letters[b.column].get(b.language, 0) + len(b.text)
    found = [max(side, key=side.get, default="") for side in letters]
    return found if all(found) and found[0] != found[1] else ["", ""]


def _ends(line: str) -> bool:
    """Whether a sentence may end with this line; the mark of a footnote after it does not count."""
    return line.rstrip("0123456789").endswith(_SENTENCE_END)


def _minister(lines: list[str]) -> bool:
    """A paragraph that is a minister's signature: the title, on one or more lines, and the name behind its last comma
    or still to come. "De minister antwoordt bevestigend" opens a sentence (56K0294002, 56K0297007)."""
    text = " ".join(lines)
    name = text.rpartition(",")[2].strip()
    return (bool(_MINISTER.match(text)) and "," in text and len(lines) <= TITLE_MAX_LINES
            and sum(bool(_MINISTER.match(line)) for line in lines) == 1
            and (not name or bool(_BARE_NAME.match(name) or _NAME_LINE.match(name))))


def _label(text: str) -> str:
    """A group's label without its marks, so that "(Ecolo/Groen" is the label of "(Ecolo-Groen)"."""
    return "".join(ch for ch in text.casefold() if ch.isalpha())


def _name_line(line: str) -> bool:
    return bool(_NAME_LINE.match(line)) and not _NEW.search(line.casefold())  # "HOOFDSTUK I (NIEUW)" is a target


def _labels(blocks) -> frozenset:
    """The labels the sheet prints in brackets behind a name, in lines printed as they should be."""
    return frozenset(_label(line[line.rindex("("):]) for b in blocks if b.role in TEXT_ROLES
                     for line in map(str.strip, b.text.split("\n")) if _name_line(line))


def _misprinted(line: str) -> list[str]:
    """The labels a misprinted name line may carry, [] when the line does not read like one. Without its opening bracket
    ("Jean Luc Crucke MR)") every end of the line behind two words of a name may be the label."""
    if m := _LOOSE_NAME.match(line):
        return [_label(m["label"])]
    m = _NO_OPENING.match(line)
    words = m["words"].split() if m else []
    return [_label(" ".join(words[k:])) for k in range(2, len(words)) if _LOOSE_WORDS.match(" ".join(words[:k]))]


def _signs(lines: list[str], i: int, labels: frozenset) -> bool:
    """Whether line i of a paragraph is a name line. A misprinted one is when the sheet prints its label correctly under
    another name, or when it stands between two name lines ("Goffin MR)" on 56K1093006, which prints no other "MR")."""
    if _name_line(lines[i]):
        return True
    found = _misprinted(lines[i])
    return bool(found) and (not labels.isdisjoint(found) or (0 < i < len(lines) - 1 and _name_line(lines[i - 1]) and _name_line(lines[i + 1])))


def _name_left(lines: list[str], labels: frozenset) -> str:
    """The first line of a text that reads like a signature all the same, whatever ends it: a name with a label of the
    sheet, or a line that starts no later than a sentence does and ends on such a label in brackets ("(PS)" under a name)."""
    for i, line in enumerate(lines):
        core = line.rstrip(" .,;:!?”»\"")
        if not _NEW.search(core.casefold()) and not labels.isdisjoint(_misprinted(core)):
            return line
        if line.endswith(")") and "(" in line and _label(line[line.rindex("("):]) in labels and (i == 0 or _ends(lines[i - 1]) or line.startswith("(")):
            return line
    return ""


def _tail(lines: list[str], labels: frozenset) -> int:
    """Where the signatures that close a paragraph begin: the lines from there on are names. A paragraph's names stand
    under a finished sentence, so a name line that goes on with an unfinished one belongs to it."""
    tail = len(lines)
    while tail:
        if _signs(lines, tail - 1, labels):
            tail -= 1
        elif tail >= 2 and _BARE_NAME.match(lines[tail - 1]) and _title(lines[tail - 2]):
            tail -= 2  # a minister's title and name under the last sentence of a paragraph (56K0914005)
        else:
            break
    if (0 < tail < len(lines) and not _title(lines[tail]) and not _ends(lines[tail - 1])
            and _heading(lines[tail - 1]) is None):
        tail += 1
    return tail


def _signatures(lines: list[str], anchor: str) -> list[tuple[str, str]]:
    """One signature per printed line; a minister's title and the name under it are one."""
    out, i = [], 0
    while i < len(lines):
        pair = i + 1 < len(lines) and _title(lines[i]) and _BARE_NAME.match(lines[i + 1])
        out.append((f"{lines[i]} {lines[i + 1]}" if pair else lines[i], anchor))
        i += 2 if pair else 1
    return out


def _side(b) -> int | str:
    """Of a block in a band of one or two columns: 0 = left column, 1 = right column, "wide" = across the middle."""
    if b.columns == 2:
        return b.column
    return 0 if b.x1 <= MID + MARGIN else 1 if b.x0 >= MID - MARGIN else "wide"


_ENUMERATOR = re.compile(r"^(?:\(?[a-z0-9]{1,3}[)°.]|[-–—•])$", re.I)


def _numbered(marks: list, texts: list) -> tuple[dict, set]:
    """The numbers of notes that stand in a column of their own, each put before the line of the notes it stands level with:
    ({anchor of the notes: their text}, the anchors of the numbers left alone). Several notes can be one paragraph, and one
    note several. The lines are taken to stand evenly apart, which white between two notes of a paragraph spoils: when one
    number is level with no line, or with the line another number stands at, the places of the others are in doubt too, and
    every number of the group is left alone. A number whose line opens with the same one stays alone too: the line may print it
    a second time, or open with a date ("3 maart 2020")."""
    lines = []  # (top of the line, step to the next one, anchor, number of the line)
    for b in texts:
        count = b.text.count("\n") + 1
        step = (b.bottom - b.top) / (count - 1 / 6)  # the last line has no space under it: letters of 8 points, lines 9.6 apart
        lines += [(b.top + i * step, step, b.anchor, i) for i in range(count)]
    if any(b.text.count("\n") and abs(step - NOTE_STEP) > NOTE_STEP_OFF for b in texts for _, step, anchor, i in lines if anchor == b.anchor and i == 0):
        return {b.anchor: b.text for b in texts}, {mark.anchor for mark in marks}  # white in the paragraph: no line is where it is counted
    found: dict = {}
    for mark in marks:
        top, step, anchor, i = min(lines, key=lambda line: abs(line[0] - mark.top))
        if abs(top - mark.top) <= step / LEVEL:
            found.setdefault((anchor, i), []).append(mark)
    if len(found) < len(marks):
        return {b.anchor: b.text for b in texts}, {mark.anchor for mark in marks}
    line_at = {(b.anchor, i): line for b in texts for i, line in enumerate(b.text.split("\n"))}
    alone = {level[0].anchor for place, level in found.items() if line_at[place].split()[:1] == [level[0].text.strip()]}
    for place, (mark, *_) in found.items():
        if mark.anchor not in alone:
            line_at[place] = f"{mark.text.strip()} {line_at[place]}"
    return {b.anchor: "\n".join(line_at[b.anchor, i] for i in range(b.text.count("\n") + 1)) for b in texts}, alone


def _holds_note(lines: list[str], numbers: set) -> bool:
    """Whether one of these notes opens one of the lines: the first, or one behind the end of a sentence, as a note goes on over
    the page before the next one. A number that a sentence is broken at ("qui cite / 1 article") opens none."""
    return any(len(line.split()) > 1 and line.split()[0] in numbers and (i == 0 or lines[i - 1].rstrip().endswith((".", ";", ")", "»", "”")))
               for i, line in enumerate(lines))


def _placed(blocks) -> dict:
    """What to do with each body block that does not simply stand left or right: {anchor: (side, text, footnote) |
    "skip" | "german" | "table" | "wide"}. Three layouts of three or more columns are read. A page in Dutch, French and
    German (56K1480003), whose German column is left out. A footnote: a mark (digits) and the note beside it. A point of
    a list whose letter or number stands apart ("b)" and its words): the two are one paragraph. Anything else in several
    columns within one language is a table, which is not rebuilt."""
    bands: dict = {}
    for b in blocks:
        if b.role in TEXT_ROLES and b.columns >= 3:
            bands.setdefault((b.page, b.band), []).append(b)
    out = {}
    three: dict = {}  # page -> [(left, right) of its Dutch, French and German column]
    for (page, _), members in bands.items():
        if [b.language for b in members] == ["nl", "fr", "de"]:
            before = three.get(page, [(b.x0, b.x1) for b in members])
            three[page] = [(min(x0, b.x0), max(x1, b.x1)) for (x0, x1), b in zip(before, members)]
    for b in blocks:  # every paragraph of such a page goes by the column it stands in, whatever stands beside it
        if b.role not in TEXT_ROLES or not three:
            continue
        if b.page not in three:
            if b.language == "de":  # German where the three columns are not known: it is not told what stands beside it
                out[b.anchor] = "wide"
            continue
        lines = [line.strip() for line in b.text.split("\n") if line.strip()]
        names = [bool(_misprinted(line) or _MINISTER.match(line)) for line in lines]
        place = next((i for i, (x0, x1) in enumerate(three[b.page]) if x0 - MARGIN <= b.x0 and b.x1 <= x1 + MARGIN), None)
        if place is None or (place == 2 and any(names) and not all(map(_name_line, lines))):
            out[b.anchor] = "wide"
        elif place == 2 and not any(names):
            out[b.anchor] = "german"
        else:  # the names stand in the last column, once
            out[b.anchor] = (min(place, 1), b.text, False)
    for (page, _), members in bands.items():
        if page in three:
            continue
        sides: dict = {0: [], 1: []}
        for b in members:
            if b.x1 <= MID + MARGIN:
                sides[0].append(b)
            elif b.x0 >= MID - MARGIN:
                sides[1].append(b)
            else:
                out[b.anchor] = "wide"
        apart = set()  # the numbers of notes that stand apart, also those left alone
        for side, found in sides.items():
            cols = sorted({b.column for b in found})
            marks = [b for b in found if b.column == cols[0]] if len(cols) == 2 else []
            texts = [b for b in found if len(cols) == 2 and b.column == cols[1]]
            if len(found) == 1:
                out[found[0].anchor] = (side, found[0].text, False)
            elif marks and all(_NOTE_MARK.match(b.text.strip()) for b in marks):  # the notes at the foot of the page
                numbered, alone = _numbered(marks, texts)
                apart |= {b.text.strip() for b in marks}
                out.update({b.anchor: (side, b.text.strip(), True) if b.anchor in alone else "skip" for b in marks})
                out.update({b.anchor: (side, numbered[b.anchor], True) for b in texts})
            elif len(marks) == 1 and len(texts) == 1 and _ENUMERATOR.match(marks[0].text.strip()):
                out[marks[0].anchor] = "skip"
                out[texts[0].anchor] = (side, f"{marks[0].text.strip()} {texts[0].text}", False)
            else:
                out.update({b.anchor: "table" for b in found})
        numbers = apart | {place[1].split()[0] for b in members if isinstance(place := out.get(b.anchor), tuple) and place[2] and _NOTE_TEXT.match(place[1])}
        for b in members:  # the number stands apart in one column and in the line of the note in the other (56K1249002)
            if isinstance(place := out.get(b.anchor), tuple) and not place[2] and _small_letters(b) and _holds_note(place[1].split("\n"), numbers):
                out[b.anchor] = (place[0], place[1], True)
    return out


def _last_changes(blocks) -> frozenset:
    """The numbered orders that stand directly over a justification heading in both columns: under an annexed proposal they
    are the amendment's own last changes ("3° in bijlage VI, ... het eerste lid doen vervallen."). A list that begins at
    1° belongs to the proposal."""
    runs: list[dict] = [{}, {}]  # per column: (page of the heading, numbers of the orders over it) -> their anchors
    for side in (0, 1):
        column = [b for b in blocks if b.role in TEXT_ROLES and b.columns == 2 and b.column == side]
        for i, heading in enumerate(column):
            if not _why(heading.text.strip()):
                continue
            orders: list[tuple[int, str]] = []
            for b in reversed(column[:i]):
                number = re.match(r"(\d{1,2})° ", b.text)
                if number is None or not any(_tells(b.text, language) for language in LANGUAGE_NAMES) or (orders and int(number.group(1)) != orders[0][0] - 1):
                    break
                orders.insert(0, (int(number.group(1)), b.anchor))
            if orders and orders[0][0] > 1:
                runs[side][heading.page, tuple(n for n, _ in orders)] = [anchor for _, anchor in orders]
    return frozenset(anchor for key in runs[0].keys() & runs[1].keys() for side in runs for anchor in side[key])


def _open_order(am, language: str) -> str:
    """The anchor of a numbered order above 1° that ends an annexed proposal, with or without points under it, when the
    annex holds no order with the number before it; "" when there is none."""
    annex = [p for p in am.parts if p.role == "annex" and p.language == language]
    numbers = [re.match(r"(\d{1,2})° ", p.text) for p in annex]
    last = len(annex) - 1
    while last > 0 and re.match(r"(?:[a-z]\)|[-–—•]) ?", annex[last].text):
        last -= 1
    if last < 0 or not numbers[last] or (number := int(numbers[last].group(1))) < 2:
        return ""
    return "" if any(m and int(m.group(1)) == number - 1 for m in numbers[:last]) else annex[last].anchor


def _table_rows(blocks, placed: dict) -> set:
    """The paragraphs that are rows of a table although they stand in two columns, as a wide table's do: those between
    the first and the last row that shows it, one row in between at most, and no sentence of some length. A row shows it by standing in several columns
    within one language, by reaching from the left over the middle, or by words of the other column's language. The row
    over the first of them is the header when its cells do not stand as two columns of text do: both in from the edge, and
    not alike (56K0963028)."""
    def cell(b) -> bool:
        place = placed.get(b.anchor)
        return place is None or isinstance(place, tuple) and not place[2] and not (len(b.text) >= PROSE_MIN and b.text.rstrip().endswith((".", ";")))

    pages: dict = {}
    for b in blocks:
        if b.role in TEXT_ROLES and (b.columns >= 2 or placed.get(b.anchor) in ("table", "wide")):
            pages.setdefault(b.page, {}).setdefault(b.band, []).append(b)
    languages, out = _languages(blocks), set()
    for bands in pages.values():
        rows = [bands[k] for k in sorted(bands)]
        table = [any(placed.get(b.anchor) in ("table", "wide") for b in row) for row in rows]
        if not any(table):
            continue
        prose = [any(len(b.text) >= PROSE_MIN and b.text.rstrip().endswith(".") for b in row) for row in rows]
        shows = [cells or not text and any(b.columns == 2 and b.anchor not in placed and ((b.column == 0 and b.x1 > MID + MARGIN) or b.language in LANGUAGE_NAMES and all(languages)
                                                       and b.language != languages[b.column]) for b in row) for cells, text, row in zip(table, prose, rows)]
        for start in (k for k, cells in enumerate(table) if cells):
            for step in (1, -1):
                k = start
                while (near := next((k + step * n for n in (1, 2) if 0 <= k + step * n < len(rows) and shows[k + step * n]), None)) is not None:
                    between = rows[min(k, near):max(k, near) + 1]
                    if any(prose[min(k, near) + 1:max(k, near)]) or any(_capitals(line) or _heading(line) for row in between for b in row for line in b.text.split("\n")):
                        break
                    out |= {b.anchor for row in between for b in row if cell(b)}
                    k = near
        inside = [table[k] or any(b.anchor in out for b in row) for k, row in enumerate(rows)]
        edges = [min((b.x0 for row in rows for b in row if b.columns == 2 and b.column == side), default=0) for side in (0, 1)]
        for k in range(1, len(rows)):
            row = sorted(rows[k - 1], key=lambda b: b.column)
            if not inside[k] or inside[k - 1] or [b.columns for b in row] != [2, 2] or any(b.anchor in placed for b in row):
                continue
            left, right = (b.x0 - edge for b, edge in zip(row, edges))
            if min(left, right) > MARGIN and abs(left - right) > MARGIN and not any(
                    b.text.rstrip().endswith((":", ".", ";")) or b.text.lstrip()[:1] in "•–-" or _capitals(b.text) or _heading(b.text.split("\n")[0].strip()) for b in row):
                out |= {b.anchor for b in row}
    return out


def _tells(text: str, language: str) -> bool:
    """Whether a paragraph that opens with the name of a provision goes on to say what to do with it ("Verzoek 1 vervangen
    door:"): it is the instruction, and not the target."""
    text = " ".join(text.replace("-\n", "").split())
    return bool(_DOES[language].search(text)) or (text.endswith(":") and not re.search(r"\d\s*:$", text))


def _part(line: str) -> str:
    """The letter or number that opens a target as the head of a part ("B: Art. 16/2 (nieuw)", "2/ Art. 16"), "" when none does."""
    found = _PART.match(line) if _TARGET.match(line) else None
    return (found.group(1) or found.group(2)) if found else ""


def _letter(line: str) -> str:
    """The letter or number that opens a line as the head of a part, whatever follows it, "" when none does."""
    found = _PART.match(line)
    return (found.group(1) or found.group(2)) if found else ""


def _next(part: str) -> str:
    return str(int(part) + 1) if part.isdigit() else chr(ord(part) + 1)


def _runs_on(previous: str, text: str) -> bool:
    """Whether a sentence breaks off at `previous`, so that the quotation mark that opens the next paragraph goes on with it
    (56K0854012 no. 41, over a page). Behind a number or a bracket only when more follows the quoted words ("in de kolom (4)"
    over "“Krediet”, het bedrag ... vervangen", 56K1280009 no. 17): a paragraph that is one quotation is wording."""
    if _ANNOUNCES.search(previous + ":"):
        return False
    return previous[-1:].isalpha() or bool(re.search(r"[\d)]$", previous) and re.match(r"[“«\"][^“”«»\"]*[”»\"],?\s+\w", text))


def _says_all(text: str, language: str, sub: bool = False) -> bool:
    """Whether a paragraph says what to do and to which provision, so that no target line is needed over it. Under a
    heading that names the amendment it amends (sub) the provision is that amendment. The order that opens a list of
    changes needs none either: each point of the list names its own, which _list_left_open tests."""
    text = " ".join(text.replace("-\n", "").split())
    if not _DOES[language].search(text) or _ABOUT_ITSELF.match(text):
        return False
    return bool(_NAMES.search(text)) or bool(_LIST_OF_CHANGES.fullmatch(text)) or (sub and not _PART_OF.search(text))


def _may_sign(line: str, labels: frozenset) -> bool:
    """Whether a line that was not read may be a name that signs, or a minister's title over one, in any form: too many
    lines are taken for one, never too few."""
    return bool(_misprinted(line) or _MINISTER.match(line) or _names_a_party(line, labels) or _name_line(line) or _ALMOST_SIGNED.match(line)
                or (_BARE_NAME.match(line) and not _capitals(line)) or (len(line) <= MAY_SIGN_MAX and _LABELLED.search(line)))


def _may_begin(line: str) -> bool:
    """Whether a line that was not read may begin another amendment, an annex or an opinion, whose names sign that."""
    return bool(_HEAD_LIKE.match(line) or _NUMBERED.match(line) or _AMENDMENT.match(line) or _new_target(line) or _LOOSE_HEADING.match(line)
                or (_ANNEXED.match(line) and not re.match(r"(?:vergelijkende )?tab(?:el|leau)", line, re.I)))  # nobody signs a table


def _names_known(am, unread: list[tuple[str, str]], dropped: list, order_of: dict, places: dict, labels: frozenset) -> bool:
    """Whether the names read under an amendment that is not read are the ones that sign it, and all of them. unread: every
    line under its heading that was not read, with its anchor, an annex behind the names included; dropped: the parts that were
    read and are not stored, as nothing half read is kept. No reason puts the names
    in doubt; none of those lines may be a name or begin something else; and no place that was not read lies between two
    names, nor a heading in capitals that both columns print before the last one, as it may open an annex. An annex that
    begins on a page behind the last name says nothing about the names (56K0963003 no. 6, 56K0714007 no. 5); under a line in
    capitals that is no title of an annex, only when it holds no name of a member, which may go on with them."""
    kinds = {i.key.split(f"-{am.number}")[0] for i in am.problems}
    if not am.signatures or not kinds <= _NAMES_KNOWN:
        return False
    # An unclosed bracket under the heading takes the whole column into the marker (56K1378029 no. 36, 56K1470003 no. 24).
    lines = unread + [(part.anchor, line) for part in am.parts if part.role == "marker" for line in part.text.split("\n")]
    names = [order_of[anchor] for _, anchor in am.signatures]
    first, last = min(names), max(names)
    closed = next(places[anchor][0] for _, anchor in am.signatures if order_of[anchor] == last)
    behind = next(((anchor, line) for anchor, line in unread if order_of[anchor] > last), None)
    titled = bool(behind and _ANNEXED.match(behind[1]) and not behind[1].endswith("."))
    if (behind and places[behind[0]][0] > closed and (titled or _capitals(behind[1])) and not _may_sign(behind[1], labels)
            and (titled or not any(order_of[anchor] > last and (_names_a_party(line, labels) or not labels.isdisjoint(_misprinted(line))) for anchor, line in unread))):
        lines = [(anchor, line) for anchor, line in lines if order_of[anchor] <= last]
    if any(line == NO_LETTERS or _may_sign(line, labels) or _may_begin(line) for _, line in lines):
        return False
    # What was read into the amendment holds no line in the form of a name or heading that the reader knows; one in another form
    # leaves the same doubt as it does in a column that was not read.
    if any(_LOOSE_HEADING.match(line) or _NUMBERED.match(line) or _AMENDMENT.match(line) or _LABELLED_NAME.match(line) for part in dropped for line in part.text.split("\n")):
        return False
    if sum(_why(line) for _, line in lines) > len(LANGUAGE_NAMES):  # more justifications than one amendment has
        return False
    opens = [order_of[i.anchor] for i in am.problems if i.key.startswith("capitals-")]
    return (not any(first <= order_of[anchor] <= last for anchor in {anchor for anchor, _ in unread} | {i.anchor for i in am.problems if i.anchor})
            and not (len(opens) == len(LANGUAGE_NAMES) and min(opens) < last))


def _list_left_open(am, language: str) -> str:
    """Why an amendment that opens with the order of a list of changes does not say what it changes, "" when it does: both
    columns print the order and the same numbers below it, and each change names a provision outside its quoted words."""
    texts = {lang: [part for part in am.parts if part.language == lang and part.role in ("target", "instruction", "proposed")] for lang in LANGUAGE_NAMES}
    if not texts[language] or not _is_list(texts[language][0]):
        return ""
    if language in am.sub_of:  # each change is about the amendment it amends
        return ""
    if not all(parts and _is_list(parts[0]) for parts in texts.values()):
        return "only one column opens with the order of a list of changes"
    said = {lang: _changes([part.text for part in parts if part.role == "instruction"]) for lang, parts in texts.items()}
    if not said[language]:
        return "no numbered change follows the order of a list of changes"
    if len({tuple(number for number, _ in found) for found in said.values()}) > 1:
        return "the two columns do not print the same numbered changes"
    for _, words in said[language]:
        if not _CHANGED.search(_unquoted(words)):
            return f"a change of the list does not name the provision it is about ({words[:60]!r})"
    return ""


def _changes(paragraphs: list[str]) -> list[tuple[str, str]]:
    """The numbered changes under the order of a list, (number, words): by the lines that open with a number, however the
    lines are divided into paragraphs. The points a), b) of a change belong to it; a list without numbers goes by its letters."""
    found: list[list[str]] = []
    lines = [line.strip() for text in paragraphs for line in text.split("\n")]
    opens = _CHANGE if any(map(_CHANGE.match, lines)) else _LETTERED
    for line in lines:
        if m := opens.match(line):
            found.append([m[0].strip(" .)"), line])
        elif found:
            found[-1][1] += " " + line
    return [(number, words) for number, words in found]


def _unquoted(text: str) -> str:
    """The words outside every quotation mark, also where one quotation stands in another."""
    out, depth = [], 0
    for ch in text:
        if ch in "“«":
            depth += 1
        elif ch in "”»":
            depth = max(0, depth - 1)
        elif ch == '"':
            depth = 0 if depth else 1
        elif not depth:
            out.append(ch)
    return "".join(out)


def _is_list(part) -> bool:
    return part.role == "instruction" and bool(_LIST_OF_CHANGES.match(" ".join(part.text.split())))


def _paragraphs(am, language: str) -> list[list]:
    """The amending text of one language: the parts of each paragraph, in printed order."""
    out: list[list] = []
    for part in am.parts:
        if part.language == language and part.role in ("instruction", "proposed"):
            if out and out[-1][0].anchor == part.anchor:
                out[-1].append(part)
            else:
                out.append([part])
    return out


def _unpaired(paragraphs: list[list]) -> str:
    """Where a quotation mark closes wording that the instructions before it did not open, "" when none does."""
    open_marks = 0
    for part in (part for parts in paragraphs for part in parts if part.role == "instruction"):
        for ch in part.text:
            open_marks += (ch in "“«") - (ch in "”»")
            if open_marks < 0:
                return part.anchor
    return ""


def _flat(parts: list) -> str:
    return " ".join(" ".join(part.text for part in parts).split())


def _division(paragraphs: list[list]) -> list[bool]:
    """For each paragraph whether it is proposed wording and nothing else. One that opens its wording on a line of its own
    is an instruction, as one whose wording runs on within the line is."""
    return [all(part.role == "proposed" for part in parts) for parts in paragraphs]


def _faults(paragraphs: list[list], division: list[bool]) -> int:
    """How often a division does not fit the words of the column: wording that is not announced by a colon, or whose marks
    do not close at its end; an instruction that announces wording and has none after it."""
    faults, i = 0, 0
    texts = [_flat(parts) for parts in paragraphs]
    while i < len(texts):
        if not division[i]:
            faults += bool(_ANNOUNCES.search(texts[i])) and not (i + 1 < len(texts) and division[i + 1])
            i += 1
            continue
        end = i
        while end < len(texts) and division[end]:
            end += 1
        wording = "".join(texts[i:end])
        faults += i == 0 or not texts[i - 1].endswith(":")
        faults += sum((ch in "“«") - (ch in "”»") for ch in wording) != 0 or wording.count('"') % 2
        i = end
    return faults


def _unsaid(paragraphs: list[list], division: list[bool]) -> str:
    """The first instruction that announces wording and has none after it: its anchor, "" when there is none."""
    after = [*division[1:], False]
    return next((parts[0].anchor for parts, wording, follows in zip(paragraphs, division, after)
                 if not wording and (not follows and _ANNOUNCES.search(_flat(parts))
                                     or any(part.role == "instruction" and any(_ANNOUNCES.search(line) for line in part.text.split("\n")[:-1]) for part in parts)
                                     and not any(part.role == "proposed" for part in parts))), "")


def _nested(paragraphs: list[list]) -> list[bool]:
    """An announced paragraph that announces wording in its turn ("2° een bepaling onder 1°/1 invoegen, luidende:" over
    "1°/1 ... wordt een lid ingevoegd, luidende:") is the first line of the wording (56K0272002)."""
    division = _division(paragraphs)
    announces = [bool(_ANNOUNCES.search(_flat(parts))) for parts in paragraphs]
    for i in range(1, len(paragraphs) - 1):
        if not division[i] and announces[i] and announces[i - 1] and division[i + 1]:
            division[i] = True
    return division


def _orders(text: str, language: str) -> bool:
    """Whether a paragraph tells the reader to change the text, as an instruction does and the wording of a law does not:
    "de bepaling onder 2° vervangen als volgt", not "wordt vervangen"; "remplacer le 2°", not "est remplacé"."""
    text = _LEAD.sub("", re.sub("“[^“”]*”", "“”", text))
    if language == "nl":
        return bool(_DOES["nl"].search(text)) and not re.search(r"\b(?:wordt|worden|kan|kunnen|mag|mogen|moet|moeten|zal|zullen|te)\b", text)
    return bool(_ORDER_FR.search(text))


def _item(text: str) -> str:
    """The item of a list that a paragraph opens with, as "b)" or "2°", "" when it opens with none."""
    found = _ITEM.match(text)
    return found.group(1) if found else ""


def _instructs(texts: list[str], division: list[bool], i: int, language: str) -> bool:
    """Whether paragraph i, met behind wording, is the next instruction. An item goes with the item before it: "b)" is an
    instruction when "a)" was one, and wording when "a)" stands in the wording. Any other paragraph is one when it gives an
    order and the wording before it ends on a closing mark."""
    if _MARKED.match(texts[i]):
        return False
    if item := _item(texts[i]):
        before = _before(item)
        for k in range(i - 1, -1, -1):
            if before and _item(texts[k].lstrip("“«")) == before:
                return not division[k]
        if item in ("a)", "i)", "1°") and texts[i - 1].endswith(":"):
            return not division[i - 1]  # a list goes with the paragraph that announces it
    return bool(_CLOSES.search(texts[i - 1])) and _orders(texts[i], language)


def _before(item: str) -> str:
    name, mark = item[:-1], item[-1]
    if name in ("ii", "iii", "iv"):
        return {"ii": "i)", "iii": "ii)", "iv": "iii)"}[name]
    if name.isdigit():
        return f"{int(name) - 1}{mark}" if int(name) > 1 else ""
    return chr(ord(name) - 1) + mark if name > "a" else ""


def _restarts(paragraphs: list[list], division: list[bool], language: str) -> set[int]:
    """The paragraphs of the wording that read as an instruction, where a mark opened before them is never closed: the
    wording may have run on over the next instruction (56K1342003 no. 11). Where the marks do close, the wording itself
    holds an order (56K1401007 no. 31)."""
    texts = [_flat(parts) for parts in paragraphs]
    found = set()
    for i in range(1, len(texts)):
        if division[i] and division[i - 1] and (_instructs(texts, division, i, language) or not _item(texts[i]) and not _MARKED.match(texts[i]) and _orders(texts[i], language)):
            first, end = i, i
            while first and division[first - 1]:
                first -= 1
            while end < len(texts) and division[end]:
                end += 1
            if sum((ch in "“«") - (ch in "”»") for text in texts[first:end] for ch in text) > 0:
                found.add(i)
    return found


def _by_order(paragraphs: list[list], language: str) -> list[bool] | None:
    """The division told without counting marks: wording begins under a colon, with a quotation mark or where the
    instruction announces it, and runs to the last paragraph that ends on a closing mark before the next instruction.
    None when that is not clear."""
    texts = [_flat(parts) for parts in paragraphs]
    out = [False] * len(texts)
    i = 1
    while i < len(texts):
        if out[i - 1] or not (texts[i - 1].endswith(":") and (_MARKED.match(texts[i]) or _ANNOUNCES.search(texts[i - 1])) or _ANNOUNCES.search(texts[i - 1] + ":")):
            i += 1
            continue
        out[i:] = [True] * (len(out) - i)
        stop = next((k for k in range(i + 1, len(texts)) if _instructs(texts, out, k, language)
                     or not _item(texts[k]) and not _MARKED.match(texts[k]) and _orders(texts[k], language)), len(texts))
        out[i:] = [False] * (len(out) - i)
        if stop < len(texts) and not _CLOSES.search(texts[stop - 1]):
            return None  # an order inside wording that has not closed
        last = next((k for k in range(stop - 1, i - 1, -1) if _CLOSES.search(texts[k])), None)
        if last is None:
            return None
        out[i:last + 1] = [True] * (last + 1 - i)
        i = last + 1
    return out


def _small_letters(b) -> bool:
    """Whether a block is set in the small letters of a note: lines of at most 9.2 points, running text at least 9.9; a line
    alone 8.1 against 9.0 (all sheets of legislature 56)."""
    lines = b.text.count("\n") + 1
    return 0 < (b.bottom - b.top) / lines < (SMALL_LINES if lines > 1 else SMALL_LINE)


def _footnotes(am, places: dict, small: set) -> None:
    """Give a note at the foot of the page its role, when its number stands in the line of the note itself: both columns
    print a paragraph with the same number side by side, no other text of the amendment follows them on the page, and the
    text before one of them holds that number set against a word or a mark ("van de EU2;”"), which a unit ("m2") is not.
    In a justification, where a line may begin with any number, the two are notes when both are set in small letters."""
    notes_below: dict = {}
    for part in am.parts:
        if part.role == "justification" and part.anchor in small and (found := _NOTE_TEXT.match(part.text)):
            notes_below.setdefault((places[part.anchor], part.text.split()[0]), []).append(part)
    for pair in notes_below.values():
        if {part.language for part in pair} == {"nl", "fr"}:
            for part in pair:
                part.role = "footnote"
    seen: dict = {"nl": "", "fr": ""}
    beside: dict = {}
    for part in am.parts:
        if part.role not in ("instruction", "proposed"):
            continue
        if found := _NOTE.match(part.text):
            number = found.group(1)
            marked = bool(re.search(rf"(?:(?<!\bm)(?<!\b[kcd]m)(?<!\bCO)(?<!\bA)(?<=[^\W\d_])|(?<!\d)[”»;,.]|\b(?:19|20)\d\d){number}(?!\.?\w|[)°%])", seen[part.language]))
            beside.setdefault((places[part.anchor], number), []).append((part, marked))
        seen[part.language] += part.text + "\n"
    notes = {id(part) for found in beside.values() if any(marked for _, marked in found) for part, _ in found}
    below: dict = {}  # (page, language) -> the last band with text that is no note
    for part in am.parts:
        if part.role in ("instruction", "proposed") and id(part) not in notes:
            page, band = places[part.anchor]
            below[page, part.language] = max(band, below.get((page, part.language), band))
    for found in beside.values():
        page, band = places[found[0][0].anchor]
        if any(below.get((page, language), -1) > band for language in ("nl", "fr")):
            continue
        if {part.language for part, _ in found} == {"nl", "fr"} and any(marked for _, marked in found):
            for part, _ in found:
                part.role = "footnote"


def _take(am, paragraphs: list[list], division: list[bool]) -> None:
    """Give each paragraph the role the division says, whole, where its own is another."""
    for parts, wording, own in zip(paragraphs, division, _division(paragraphs)):
        if wording != own:
            parts[0].role = "proposed" if wording else "instruction"
            parts[0].text = "\n".join(part.text for part in parts)
            for part in parts[1:]:
                am.parts.remove(part)


def _misprints(paragraphs: list[list], division: list[bool]) -> tuple[str, str]:
    """The quotation marks of a column that do not fit a division, for the note: (which mark, and where; the first place)."""
    found, places = [], []
    if anchor := _unpaired([parts for parts, wording in zip(paragraphs, division) if not wording]):
        found.append(f"a mark at {anchor} closes what nothing opened")
        places.append(anchor)
    i = 0
    while i < len(paragraphs):
        end = i
        while end < len(paragraphs) and division[end]:
            end += 1
        if end > i:
            wording, anchor = "".join(_flat(parts) for parts in paragraphs[i:end]), paragraphs[i][0].anchor
            before = len(found)
            open_marks = sum((ch in "“«") - (ch in "”»") for ch in wording)
            if wording[0] in "‘'":
                found.append(f"the wording at {anchor} opens with the single mark {wording[0]}")
            elif not re.search("[“”«»\"]", wording):
                found.append(f"the wording at {anchor} stands without quotation marks")
            elif not _MARKED.match(wording):
                found.append(f"the opening mark of the wording at {anchor} is missing")
            elif wording[0] in "”»":
                found.append(f"the wording at {anchor} opens with the closing mark {wording[0]}")
            elif open_marks:
                found.append(f"the wording at {anchor} has {'more opening than closing' if open_marks > 0 else 'more closing than opening'} marks")
            places += [anchor] * (len(found) - before)
        i = max(end, i + 1)
    if not found:  # the marks pair, and place the wording elsewhere
        k = next((k for k, own in enumerate(_division(paragraphs)) if own != division[k]), 0)
        places.append(paragraphs[k][0].anchor)
        found.append(f"by them the paragraph at {places[0]} is {'an instruction' if division[k] else 'wording'}")
    return ", ".join(found), places[0]


def _receives(paragraphs: list[list], division: list[bool], language: str) -> bool:
    """Whether a column can take a division that its own marks do not give: wording stands only under a colon (or under an
    announcement whose colon is missing), what gives an order is not wording, and what a mark opens or closes is."""
    texts = [_flat(parts) for parts in paragraphs]
    for i, text in enumerate(texts):
        if division[i]:
            if (i == 0 or not division[i - 1]) and not (i and (texts[i - 1].endswith(":") or _ANNOUNCES.search(texts[i - 1] + ":"))):
                return False
            if i and division[i - 1] and _instructs(texts, division, i, language):
                return False
        elif _MARKED.match(text) or (_unpaired(paragraphs[max(0, i - 1):i + 1]) and not _LEAD.match(text) and not _orders(text, language)):
            return False
    return True


def _side_by_side(am, places: dict) -> str:
    """Tell the proposed wording from the instruction where the marks of a column mislead: a mark left out, doubled or turned
    round makes the rest of a column wording, or none of it. The columns hold the same text in two languages, so when each
    paragraph stands beside one of the other column, the misprinted column takes the division of the other, but only when
    that one fits its own marks and announcements without a fault and the column can take it. Otherwise the division told
    without counting marks is used, and only when both columns give the same. The amendment gets a note that says which.
    Returns the language whose marks leave it open ("both" when neither can be preferred), "" when nothing is open."""
    sides = {language: _paragraphs(am, language) for language in ("nl", "fr")}
    bad = {language: bool(_unpaired(side)) for language, side in sides.items()}
    where = [[places[parts[0].anchor] for parts in side] for side in sides.values()]
    beside = where[0] == where[1] and len(set(where[0])) == len(where[0])
    own = {language: _division(side) for language, side in sides.items()}
    late = {language: _restarts(side, own[language], language) for language, side in sides.items()}
    first = next((language for language in bad if bad[language]), "both")
    if not beside:
        return first if any(bad.values()) else "both" if any(late.values()) else ""
    if not any(bad.values()) and own["nl"] == own["fr"] and not late["nl"] & late["fr"]:
        return ""  # an order that only one language prints is a way of wording the law there
    fits = [language for language, side in sides.items() if not bad[language] and not late[language] and not _faults(side, own[language])]
    if len(fits) == 1 and (own["nl"] == own["fr"] or _receives(sides["fr" if fits[0] == "nl" else "nl"], own[fits[0]], "fr" if fits[0] == "nl" else "nl")):
        division, how = own[fits[0]], f"as in the {LANGUAGE_NAMES[fits[0]]} column beside it"
    else:
        division = _by_order(sides["nl"], "nl")
        if division is None or division != _by_order(sides["fr"], "fr"):
            return first
        how = "by the announcements and the closing marks, which give the same in both columns"
    worded = any(division) or any(part.role == "proposed" for side in sides.values() for parts in side for part in parts)
    for language, side in sides.items():
        if own[language] != division or bad[language]:
            misprint, anchor = _misprints(side, division)
            am.notes.append(Issue(f"wording-{am.number}-{language}", f"amendment {am.number}: the quotation marks of the {LANGUAGE_NAMES[language]} column are misprinted "
                                  f"({misprint}); " + ("its proposed wording was told from the instruction " if worded else "it has no proposed wording, ") + how, anchor))
        _take(am, side, division)
    return ""


def _quoted_at_end(text: str) -> int:
    """Where the quotation begins that a colon announces and that runs to the end of a paragraph ("aanvullen met de volgende
    zin: “De bestanden ...”."), -1 when the paragraph has none. The number of a note may stand behind the closing mark."""
    for found in _RUN_ON.finditer(text):
        depth, rest = 0, re.sub(r"(?<=[”»\"])\d{1,2}$", "", text[found.end():].rstrip(" \n.;,")).rstrip(" \n.;,")
        for i, ch in enumerate(rest):
            if ch == '"':  # the same mark opens and closes
                depth += -1 if depth else 1
            else:
                depth += (ch in "“«") - (ch in "”»")
            if depth <= 0:
                if i == len(rest) - 1 and depth == 0:
                    return found.end()
                break
    return -1


def _split_wording(am, parts: list, at: int) -> None:
    """Make one instruction and one wording of the parts of a paragraph, whose text has its wording from `at` on."""
    first, text = parts[0], "\n".join(p.text for p in parts)
    am.parts = [p for p in am.parts if not any(p is q for q in parts[1:])]
    first.text = text[:at].rstrip()
    am.parts.insert(next(i for i, p in enumerate(am.parts) if p is first) + 1, PartRec(first.language, "proposed", text[at:], first.anchor))


def _same_roles(am, places: dict) -> str:
    """Give two paragraphs side by side the same roles where only the line ends set them apart: one column prints the quoted
    words on a line of their own, which reads as wording, and the other runs them on in the instruction. Announced by a
    colon and closing the paragraph they are wording in both (56K1619005 no. 19). Where the other column has no such colon the
    paragraph is one instruction that quotes words, in both (56K0854012 no. 29). When only one language has wording after
    that, the sheet prints two different changes, and a note says so. Returns the anchor of a pair that is neither, ""
    when there is none."""
    sides = {language: {} for language in ("nl", "fr")}
    for language, side in sides.items():
        for parts in _paragraphs(am, language):
            side.setdefault(places[parts[0].anchor], []).append(parts)
    for place in sides["nl"].keys() & sides["fr"].keys():
        pair = sides["nl"][place], sides["fr"][place]
        if len(pair[0]) != 1 or len(pair[1]) != 1:
            continue
        one, two = pair[0][0], pair[1][0]
        if {p.role for p in one} == {p.role for p in two}:
            continue
        mixed, plain = (one, two) if len({p.role for p in one}) == 2 else (two, one)
        if len({p.role for p in mixed}) != 2 or {p.role for p in plain} != {"instruction"}:
            return mixed[0].anchor
        text = "\n".join(p.text for p in plain)
        at = _quoted_at_end(text)
        if at > 0 and [p.role for p in mixed] == ["instruction", "proposed"] and mixed[0].text.endswith(":"):
            _split_wording(am, plain, at)
        elif _RUN_ON.search(text):  # wording is announced here, and where it ends is not told
            return plain[0].anchor
        else:
            mixed[0].role, mixed[0].text = "instruction", "\n".join(p.text for p in mixed)
            am.parts = [p for p in am.parts if not any(p is q for q in mixed[1:])]
    worded = [language for language in ("nl", "fr") if am.text(language, "proposed")]
    if len(worded) == 1:
        # The wording may stand in a paragraph of its own in one column and run on in the other.
        for part in [p for p in am.parts if p.language != worded[0] and p.role == "instruction"]:
            if (at := _quoted_at_end(part.text)) > 0:
                _split_wording(am, [part], at)
        worded = [language for language in ("nl", "fr") if am.text(language, "proposed")]
    if len(worded) == 1:
        anchor = next(p.anchor for p in am.parts if p.language == worded[0] and p.role == "proposed")
        am.notes.append(Issue(f"wording-{am.number}-print", f"amendment {am.number}: only the {LANGUAGE_NAMES[worded[0]]} column prints proposed wording, from {anchor} on: "
                              "on the sheet the two languages do not order the same change", anchor))
    return ""


def _shown(texts: list[str]) -> str:
    """The first words of what was left out, for a note."""
    text = " ".join(" ".join(texts).split())
    return f"“{text[:80].rstrip()}{'…' if len(text) > 80 else ''}”"


class _Column:
    """Where one column of the page is in its current amendment."""

    def __init__(self):
        self.am: AmendmentRec | None = None
        self.language = ""
        self.phase = ""  # head | body | just | lost
        self.head_anchor = self.target_anchor = ""
        self.bracket: list[str] = []  # lines of a bracket that is still open
        self.bracketed = False  # a bracket line was seen under the heading: the names are over
        self.quote = 0  # quotation marks of the proposed wording that are still open
        self.straight = False
        self.previous = ""
        self.cited = 0  # lines in which a target would make a heading of the lower-case "nr. 2 van ..." just met
        self.title: tuple[int, str] | None = None  # a minister's title whose name has not come: (place among the signatures, anchor)
        self.signed = ""  # where names were read under the text of this amendment in this column
        self.part = ""  # the letter or number of the part the amendment is in, "" when it has none
        self.lettered = False  # a part letter stood on a line of its own just before
        self.unclosed = ""  # where a part began while a mark of the wording before it was open: an instruction has to follow
        self.untargeted = False  # lost under its heading, for want of a target line
        self.annexed = ""  # "text" in an annex before its proposal, "proposal" in the proposal, "after" behind it
        self.count = 0  # paragraphs of this column gone through
        self.article: tuple[str, int] | None = None  # the last article line met inside the justification: (anchor, count then)


def read_sheet(blocks) -> SheetRec:
    """blocks: objects with .role .text .anchor .page .band .column .columns .x0 .x1, in reading order."""
    sheet = SheetRec()
    amendments: dict[int, AmendmentRec] = {}
    order: list[int] = []  # numbers in the order their first heading was met
    beside: dict[int, list] = {}  # number -> the amendments the two columns were in when its first heading was met
    first_side: dict[int, int] = {}
    columns = [_Column(), _Column()]
    latest: AmendmentRec | None = None
    latest_signed = 0  # the page on which names under both columns, or in each of them, signed `latest`
    over = ""  # where an annex began that belongs to no amendment
    placed, labels, languages = _placed(blocks), _labels(blocks), _languages(blocks)
    placed |= {anchor: "table" for anchor in _table_rows(blocks, placed)}
    blocks = [piece for b in blocks for piece in _apart(b, languages, labels)]
    places = {b.anchor: (b.page, b.band) for b in blocks}
    small = {b.anchor for b in blocks if b.role in TEXT_ROLES and _small_letters(b)}
    headings: dict[tuple, dict] = {}  # (page, band) -> {side: [(number, language)]}
    foreign: dict[tuple, dict] = {}  # (number, language) of a heading in the other language -> {language: letters under it}
    doubles: list[tuple] = []  # headings met twice: (page and band, amendment, language, anchor, line, what the column was in, its language)

    def fail(am: AmendmentRec, kind: str, message: str, anchor: str = "", language: str = "") -> None:
        key = f"{kind}-{am.number}" + (f"-{language}" if language else "")
        if not any(i.key == key for i in am.problems):
            am.problems.append(Issue(key, f"amendment {am.number}{f' ({language})' if language else ''}: {message}", anchor))

    def add(col: _Column, role: str, text: str, anchor: str) -> None:
        last = col.am.parts[-1] if col.am.parts else None
        if last is not None and (last.language, last.role, last.anchor) == (col.language, role, anchor):
            last.text += "\n" + text
        else:
            col.am.parts.append(PartRec(col.language, role, text, anchor))

    def close_bracket(col: _Column, anchor: str) -> None:
        text = " ".join(col.bracket)
        col.bracket = []
        inner = text.strip("() ").casefold()
        if inner in _WITHDRAWN:
            col.am.withdrawn_printed[col.language] = text
        elif _SUB.search(inner):
            parent = _SUB_OF.search(text)
            if parent:
                col.am.sub_of[col.language] = int(parent.group(1))

    def unsure(col: _Column) -> None:
        fail(col.am, "target", f"a line at {col.unclosed} reads like the next part of the amendment inside wording whose quotation mark is not closed, "
                               "and no instruction follows it: it may be part of the wording", col.unclosed, col.language)
        col.unclosed = ""

    def leave(col: _Column) -> None:
        """The column goes on to another amendment, or the sheet ends: what is still open in the one it leaves."""
        am = col.am
        if am is None:
            return
        if col.title is not None:
            fail(am, "title", f"the minister's title at {col.title[1]} is not followed by a name", col.title[1], col.language)
            col.title = None
        if col.annexed == "text" and col.phase == "annex":
            fail(am, "annex", "the proposal annexed to the amendment does not begin with a line “VOORSTEL” or “PROPOSITION”, so its end is not known",
                 am.parts[-1].anchor, col.language)
        if col.phase not in ("body", "just", "annex"):
            return
        if col.unclosed:
            unsure(col)
        last = next((p for p in reversed(am.parts) if p.language == col.language and p.role != "footnote"), None)
        if last is not None and last.role in ("instruction", "justification"):
            line = last.text.split("\n")[-1]
            above = last.text.split("\n")[-2:-1]
            if _misprinted(line) and (not above or _ends(above[0])):
                fail(am, "signature", f"the last line at {last.anchor} reads like a signature whose group the reader does not know ({line[:60]!r})", last.anchor, col.language)
            if _MINISTER.match(last.text) and not _ends(line):
                fail(am, "signature", f"the last paragraph, at {last.anchor}, opens with a minister's title and ends no sentence ({last.text[:60]!r}): it may be a signature",
                     last.anchor, col.language)
            if not line.endswith(_SENTENCE_END[:-1]) and (_BARE_NAME.match(line) or _ALMOST_SIGNED.match(line) or _title(line)):
                fail(am, "signature", f"the last line at {last.anchor} reads like a signature and is not one the reader knows ({line[:60]!r})",
                     last.anchor, col.language)

    last_changes = _last_changes(blocks)
    sides: dict[int, set] = {}  # page -> the columns its text stands in, up to its first heading
    headed: set[int] = set()
    for b in blocks:
        if b.role in TEXT_ROLES and b.page not in headed:
            if _heading(b.text.strip().split("\n")[0].strip()):
                headed.add(b.page)
            else:
                sides.setdefault(b.page, set()).add(_side(b))
    unread: dict[int, list] = {}  # number -> (anchor, line) of every line under its heading that was not read
    nameless: dict[int, tuple] = {}  # number -> (anchor, first line) of words left out there that may be names without a party
    pieces: dict[int, list] = {}  # number -> (anchor, text, whether it is a row of a table) of what was left out of its justification
    to_all = None  # the value of `over` while annexes to all amendments are printed
    annexes: list[tuple] = []  # (amendment, [(anchor, first words) of each document or part], [the last page]) printed behind the names
    for b in blocks:
        if b.role == NOT_TEXT and b.margin:  # a page header or footer: left out, as a readable one is
            continue
        if b.role == NOT_TEXT:  # part of an amendment may be in it: that amendment is not read
            if latest is None:
                sheet.notes.append(Issue(f"unread-{b.anchor}", f"a passage at {b.anchor} {'in an annex' if over else 'before the first amendment heading'} could not be read "
                                                               f"({b.text}): an amendment may stand there", b.anchor))
            for col in columns:
                if col.am is not None and col.phase == "lost":
                    unread.setdefault(col.am.number, []).append((b.anchor, NO_LETTERS))
                elif col.am is not None:
                    fail(col.am, "unread", f"a passage at {b.anchor} could not be read ({b.text}): part of this amendment may be in it", b.anchor)
            continue
        if b.role not in TEXT_ROLES:
            continue
        where = placed[b.anchor] if b.anchor in placed else _side(b)
        if where == "german" and not any(n.key == "german" for n in sheet.notes):
            sheet.notes.append(Issue("german", f"from {b.anchor} on, a third column in German stands beside the Dutch and French ones; it was not read", b.anchor))
        if where in ("skip", "german"):
            continue
        first = [line.strip() for line in b.text.split("\n") if line.strip()]
        if _ANNEX_TO_ALL.match(" ".join(first)) and (latest is not None or over):
            for c in columns:
                leave(c)
                c.am, c.phase = None, "over"
            latest, over = None, over or b.anchor
            to_all = over
            if not any(n.key == "annex-to-all" for n in sheet.notes):
                sheet.notes.append(Issue("annex-to-all", f"from {b.anchor} on, the sheet prints annexes to all its amendments ({first[0][:60]!r}); they belong to no "
                                                         "single amendment and were not read", b.anchor))
            continue
        if over and annexes and latest is None and over != to_all and b.page > annexes[-1][2][0] and first and not _heading(first[0]):
            if _DOCUMENT_TITLE.match(first[0]):
                annexes[-1][1].append((b.anchor, _shown(first)))
            annexes[-1][2][0] = b.page
        # One column alone goes on over the page, and no name stands in it: it is the longer of the two (56K1378029 no. 6).
        goes_on = sides.get(b.page) in ({0}, {1}) and not columns[min(sides[b.page])].signed
        if (latest is not None and latest_signed and b.page > latest_signed and not goes_on and first and not _NOTE_TEXT.match(b.text) and all(c.am is latest for c in columns)
                and _tail(first, labels) and not _title(first[0]) and not _names_a_party(first[0], labels) and not _heading(first[0])):
            # The names close an amendment. What begins on a later page is a letter, an opinion or a table annexed to it
            # (56K0963003 no. 6): it is not read into the amendment, which says so. More names, and what reads like the
            # beginning of another amendment, are no annex.
            if _NUMBERED.match(first[0]) or _new_target(first[0]):
                fail(latest, "heading-like", f"behind the names, a line at {b.anchor} reads like the beginning of another amendment and was not read as one "
                                             f"({first[0][:60]!r})", b.anchor)
            latest.notes.append(Issue(f"annex-{latest.number}", "", b.anchor))
            annexes.append((latest, [(b.anchor, _shown(first))], [b.page]))
            for c in columns:
                leave(c)
                c.am, c.phase = None, "over"
            latest, over = None, b.anchor
        if over and annexes and latest is None and over != to_all and not (first and _heading(first[0])):
            unread.setdefault(annexes[-1][0].number, []).extend((b.anchor, line) for line in first)
        side, text, footnote = where if isinstance(where, tuple) else (where, b.text, False)
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if not lines:
            continue
        if footnote:
            col = columns[side]
            if col.am is not None and col.phase in ("body", "just"):
                add(col, "footnote", "\n".join(lines), b.anchor)
            elif col.am is not None:
                unread.setdefault(col.am.number, []).extend((b.anchor, line) for line in lines)
            continue
        while len(lines) > 1 and not any(ch.isalnum() for ch in lines[-1]) and _signs(lines, len(lines) - 2, labels):
            lines.pop()  # a mark alone under the names: 56K0913002 ends on "."
        tail = _tail(lines, labels)
        signed = tail == 0
        # A misprinted name over the signatures, or in a paragraph of such lines, whose label the sheet prints nowhere else.
        unknown = tail and (tail < len(lines) or all(map(_misprinted, lines))) and not lines[tail - 1].endswith((".", ";", ":", ",")) \
            and bool(found := _misprinted(lines[tail - 1])) and labels.isdisjoint(found)
        if side in ("wide", "table"):
            if latest is None:
                continue  # the cover page
            if signed:
                latest.signatures.extend(_signatures(lines, b.anchor))
                latest_signed = b.page
                continue
            if all(c.am is latest and c.phase == "just" for c in columns) and not any(_misprinted(line) or _MINISTER.match(line) or _names_a_party(line, labels) for line in lines):
                # A table or a line across both columns inside the justification: the amendment is read without it, and says so.
                pieces.setdefault(latest.number, []).append((b.anchor, "\n".join(lines), side == "table" or b.columns >= 3 or "\t" in text))
                if all(map(_BARE_NAME.match, lines)):
                    nameless[latest.number] = (b.anchor, lines[0])
                unread.setdefault(latest.number, []).extend((b.anchor, line) for line in lines)
                if len(pieces[latest.number]) == 1:
                    latest.notes.append(Issue(f"table-{latest.number}", "", b.anchor))
                continue
            unread.setdefault(latest.number, []).extend((b.anchor, line) for line in lines)
            if side == "wide":
                fail(latest, "wide", f"the text at {b.anchor} runs across both columns and cannot be given to one language ({lines[0][:60]!r})", b.anchor)
            else:
                fail(latest, "table", f"the text at {b.anchor} stands in several columns within one language (a table?), which the reader does not rebuild", b.anchor)
            continue
        col = columns[side]
        col.count += 1
        if unknown and col.phase in ("body", "just", "annex"):
            fail(col.am, "signature", f"a line at {b.anchor} reads like a signature whose group the reader does not know ({lines[tail - 1][:60]!r})", b.anchor, col.language)
        # The names that close a paragraph sign the amendment that paragraph ends in. When a heading stands in it, that
        # is the amendment the heading starts, not the one the column was in (56K0909002: no. 21 is one paragraph, from
        # its heading to its two names, under the justification of no. 20). A column that has only met its heading so far
        # keeps the names apart too, whether its target stands above them in this paragraph or is still to come.
        closing = []
        if tail < len(lines) and (col.phase == "head" or any(map(_heading, lines[:tail]))):
            closing, lines = _signatures(lines[tail:], b.anchor), lines[:tail]
            tail = len(lines)
        if col.phase == "lost" and col.untargeted:
            # Only what the amendment is about was not found (56K0532005 nos. 7 and 8): the names that close a paragraph
            # sign it as they do under an amendment that is read, and its text stays unread.
            if col.signed and tail and not _NOTE_TEXT.match(lines[0]) and not _heading(lines[0]):
                fail(col.am, "signature", f"text at {b.anchor} follows the names at {col.signed} in the same column: they may be part of it and sign nothing", b.anchor, col.language)
            if tail < len(lines):
                col.signed = b.anchor
                if b.columns == 1 or (columns[1 - side].am is col.am and columns[1 - side].signed):
                    latest_signed = b.page
                col.am.signatures.extend(_signatures(lines[tail:], b.anchor))
                lines = lines[:tail]
        if col.am is not None and col.phase in ("body", "just", "annex"):
            if col.title is not None:  # the paragraph before this one was a minister's title: this one has to be the name
                place, at = col.title
                col.title = None
                if len(lines) == 1 and _BARE_NAME.match(lines[0]) and not closing:  # 56K0913008, 56K0963003, 56K1093002
                    col.am.signatures[place] = (f"{col.am.signatures[place][0]} {lines[0]}", at)
                    continue
                fail(col.am, "title", f"the minister's title at {at} is not followed by a name ({lines[0][:60]!r})", at, col.language)
            if tail < len(lines):
                col.signed = b.anchor
                if b.columns == 1 or (columns[1 - side].am is col.am and columns[1 - side].signed):
                    latest_signed = b.page
            col.am.signatures.extend(_signatures(lines[tail:], b.anchor))
            lines = lines[:tail]
            if not lines:
                continue
            if not closing and not col.quote and not col.straight and _minister(lines):
                col.am.signatures.append((" ".join(lines), b.anchor))
                if lines[-1].endswith(","):
                    col.title = (len(col.am.signatures) - 1, b.anchor)
                continue
        for i, line in enumerate(lines):
            head = _heading(line)
            if head is not None:
                language, number, rest = head
                printed, language = language, languages[side] or language
                headings.setdefault((b.page, b.band), {}).setdefault(side, []).append((number, language))
                leave(col)
                left, left_language = col.am, col.language
                am = amendments.get(number)
                if am is None:
                    am = amendments[number] = AmendmentRec(number=number)
                    order.append(number)
                    beside[number], first_side[number] = [columns[1 - side].am, left], side
                col.am, col.language, col.phase, col.head_anchor = am, language, "head", b.anchor
                col.bracket, col.bracketed, col.quote, col.straight, col.previous, col.article, col.signed, col.cited = [], False, 0, False, "", None, "", 0
                col.part, col.lettered, col.unclosed, col.annexed, col.untargeted = "", False, "", "", False
                if language in am.sponsors_printed:
                    doubles.append(((b.page, b.band), am, language, b.anchor, line, left, left_language))
                    col.phase = "lost"
                    continue
                latest, latest_signed = am, 0
                marker = _MARKER.search(rest)
                if marker:
                    if marker.group(1).casefold() in _WITHDRAWN:
                        am.withdrawn_printed[language] = marker.group(0).strip()
                    else:
                        fail(am, "marker", f"unrecognised marker {marker.group(0)!r} in the heading", b.anchor, language)
                    rest = rest[: marker.start()].strip()
                am.sponsors_printed[language] = rest
                if printed != language:
                    foreign[number, language] = {}
                add(col, "heading", line, b.anchor)
                continue
            capitals = _headline(lines, i)
            if col.am is None or col.phase == "lost":
                if col.am is not None:
                    unread.setdefault(col.am.number, []).append((b.anchor, line))
                if col.phase == "over":
                    if (_NUMBERED.match(line) or _new_target(line) or _why(line) or _AMENDMENT.match(line)) and not any(n.key in ("behind-annex", "annex-to-all") for n in sheet.notes):
                        sheet.notes.append(Issue("behind-annex", f"behind the annex that begins at {over}, a line at {b.anchor} reads like part of an amendment "
                                                                 f"({line[:60]!r}); it was not read as one", b.anchor))
                    continue
                if col.am is None and latest is not None and _HEAD_LIKE.match(line):
                    sheet.notes.append(Issue(f"heading-like-{b.anchor}", f"a line at {b.anchor} looks like an amendment heading and was not read as one ({line[:60]!r})", b.anchor))
                elif col.am is None and not any(n.key == "before-first" for n in sheet.notes) and (
                        _article_alone(line) or _new_target(line) or (capitals and line.startswith(_JUSTIFICATION["fr"] + _JUSTIFICATION["nl"]))):
                    # The cover page prints neither. An amendment under a heading the reader does not know prints both.
                    sheet.notes.append(Issue("before-first", f"before the first amendment heading the reader knows, a line at {b.anchor} reads like part of "
                                                             f"an amendment ({line[:60]!r}): an amendment may stand there under a heading that was not "
                                                             "recognised, and it was not read", b.anchor))
                continue
            am, language = col.am, col.language
            if col.phase in ("body", "just") and i == 0 and (annex := _ANNEX.match(" ".join(lines))) and int(annex.group(1)) == am.number and not col.annexed:
                col.phase, col.annexed, col.quote, col.straight = "annex", "text", 0, False
            if (under := foreign.get((am.number, language))) is not None and b.language in LANGUAGE_NAMES:
                under[b.language] = under.get(b.language, 0) + len(line)
            cited = col.cited > 0 and (_article_alone(line) or _new_target(line) or line.casefold() in ("opschrift", "intitulé"))
            col.cited = CITED_REACH if line[:1] == "n" and _heading("N" + line[1:]) else col.cited - 1
            if _HEAD_LIKE.match(line) or cited:
                fail(am, "heading-like", f"a line at {b.anchor} looks like the heading of another amendment and was not read as one ({line[:60]!r})", b.anchor, language)
            if col.phase == "head":
                if col.bracket or line.startswith("("):
                    col.bracket.append(line)
                    col.bracketed = True
                    add(col, "marker", line, b.anchor)
                    if line.endswith(")"):
                        close_bracket(col, b.anchor)
                elif _TARGET.match(line) and len(line) <= TARGET_MAX and not (i == 0 and not _article_alone(line) and _tells("\n".join(lines), language)):
                    add(col, "target", line, b.anchor)
                    col.phase, col.target_anchor, col.part = "body", (b.anchor if i == 0 else ""), col.part or _part(line)
                elif b.anchor != col.head_anchor and i == 0 and _PART_LETTER.match(line):
                    add(col, "target", line, b.anchor)  # "A." over the target of the first part
                    col.part = line[0]
                elif b.anchor == col.head_anchor and not col.bracketed and not line.endswith(":"):
                    am.sponsors_printed[language] += " " + line  # the names run on over a second line
                    add(col, "heading", line, b.anchor)
                elif b.anchor != col.head_anchor and i == 0 and line[:1].isupper() and not capitals and _says_all("\n".join(lines), language, language in am.sub_of):
                    col.phase = "body"  # the sheet prints no target line: the instruction says what it is about (56K0532005)
                    add(col, "instruction", line, b.anchor)
                    col.previous = line
                else:
                    fail(am, "target", f"no target line (article) found after the heading; the sheet prints {line[:60]!r}", b.anchor, language)
                    unread.setdefault(am.number, []).append((b.anchor, line))
                    col.phase, col.untargeted = "lost", True
                continue
            if col.signed and col.signed != b.anchor and not _NOTE_TEXT.match(lines[0]):  # a footnote stands under the names
                fail(am, "signature", f"text at {b.anchor} follows the names at {col.signed} in the same column: they may be part of it and sign nothing", b.anchor, language)
            if col.phase == "body":
                if line == "REMARQUE" and (col.quote or col.straight):
                    capitals = False  # a line of the quoted wording
                elif capitals and _why(line):
                    line = _JUSTIFICATION[language][0]  # "VERANTWOORDING" over French text (56K0743003)
                elif capitals and (bare := line.lstrip(" .,;:-")).startswith(_JUSTIFICATION[language]):
                    line = bare  # ".JUSTIFICATION" (56K1378035)
                if capitals and _new_target(line.capitalize()) and am.parts[-1 - (am.parts[-1].language != language)].role == "target":
                    add(col, "target", line, b.anchor)  # "HOOFDSTUK 3 (NIEUW)" under "Art. 128"
                    continue
                named = len(lines) == 1 and line.rstrip(" :").upper() in _JUSTIFICATION[language]  # "Verantwoording"
                if named and not capitals and (col.quote or col.straight):
                    fail(am, "justification", f"a line at {b.anchor} reads like the heading of the justification ({line[:60]!r}) inside wording whose quotation "
                                              "mark is not closed: it may be part of the wording", b.anchor, language)
                if named or (capitals or _WHY.match(line)) and line.startswith(_JUSTIFICATION[language]) and (line != "REMARQUE" or not (col.quote or col.straight)):  # also inside wording whose quotation marks never close
                    if col.unclosed:
                        unsure(col)
                    col.phase, col.quote, col.straight = "just", 0, False
                    if line.rstrip(" :").upper() not in _JUSTIFICATION[language]:
                        add(col, "justification", line, b.anchor)  # "VERANTWOORDING (AMENDEMENTEN 5 TOT 9)": kept as printed
                    continue
                if capitals and not col.quote and not col.straight and not line.startswith(_QUOTE_OPEN):
                    fail(am, "capitals", f"a line in capitals at {b.anchor} is not a heading the reader knows ({line[:60]!r})", b.anchor, language)
                    unread.setdefault(am.number, []).append((b.anchor, line))
                    col.phase = "lost"
                    continue
                if b.anchor == col.target_anchor and len(" ".join(lines)) <= TARGET_LINES_MAX and not _tells("\n".join(lines), language):
                    add(col, "target", line, b.anchor)  # "Art. 5/1 tot 5/3" over "(nieuw)", or a target over two lines
                    continue
                is_open = bool(col.quote or col.straight)
                if col.unclosed and (not _article_alone(line) if col.lettered else not (i == 0 and _DOES[language].search("\n".join(lines)))):
                    unsure(col)
                if not col.lettered:
                    col.unclosed = ""
                if col.part and len(line) <= TARGET_MAX and (letter := line[0] if _PART_LETTER.match(line) else _letter(line)):
                    alone = bool(_PART_LETTER.match(line))
                    if not is_open and _article_alone(_PART.sub("", line)) or letter == _next(col.part) and (alone or _article_alone(_PART.sub("", line)) or not is_open and _TARGET.match(line) and not _tells(line, language)):
                        # "B: Art. 16/2 (nieuw)", or "B." over it: the next part of the amendment, also where a mark was left open
                        add(col, "target", line, b.anchor)
                        if is_open:
                            col.unclosed = b.anchor
                            am.notes.append(Issue(f"wording-{am.number}-{language}", f"amendment {am.number}: the wording before {b.anchor} in the {LANGUAGE_NAMES[language]} "
                                                  "column has more opening than closing quotation marks; it was taken to end where the next part of the amendment begins", b.anchor))
                        col.part, col.quote, col.straight, col.previous, col.lettered = letter, 0, False, "", alone
                        continue
                    if is_open and _article_alone(_PART.sub("", line)) and letter != "A" and letter != "1":
                        fail(am, "target", f"a line at {b.anchor} reads like a part of the amendment ({line[:60]!r}) that does not follow the part before it", b.anchor, language)
                    if not is_open and letter == _next(col.part):
                        col.part = letter  # "B: Artikel 5 weglaten.": the instruction of the next part
                if col.lettered and _TARGET.match(line) and len(line) <= TARGET_MAX and not _tells(line, language):
                    add(col, "target", line, b.anchor)  # "Art. 10" under "B."
                    col.lettered, col.previous = False, ""
                    continue
                col.lettered = False
                if len(lines) == 1 and not col.quote and not col.straight and (_article_alone(line) or _part(line) in ("A", "1") and not _tells(line, language)):
                    add(col, "target", line, b.anchor)  # a second article without a letter (56K1536005 no. 20), or parts under one target for all
                    col.part, col.previous = _part(line) or col.part, ""
                    continue
                if col.quote or col.straight or (line.startswith(_QUOTE_OPEN) and (col.previous.endswith((":", ".")) or i == 0 and not _runs_on(col.previous, "\n".join(lines)))):
                    role = "proposed"
                    col.quote = max(0, col.quote + line.count("“") + line.count("«") - line.count("”") - line.count("»"))
                    if line.count('"') % 2:
                        col.straight = not col.straight
                else:
                    role = "instruction"
                add(col, role, line, b.anchor)
                col.previous = line
                continue
            if col.phase == "annex":
                if line in _PROPOSAL and col.annexed == "text":
                    col.annexed = "proposal"
                elif col.annexed != "text" and (capitals and (_why(line) or line.startswith(_JUSTIFICATION[language])) or len(lines) == 1 and line.rstrip(" :").upper() in _JUSTIFICATION[language]):
                    if col.annexed == "proposal" and (change := _open_order(am, language)):
                        fail(am, "annex", f"the numbered change at {change} stands between the proposal and the justification, and the two columns or its number do not "
                                          "show whether it belongs to the amendment or to the proposal", change, language)
                    col.phase, col.previous = "just", ""
                    continue
                elif col.annexed == "proposal" and i == 0 and b.anchor in last_changes:
                    col.annexed = "after"
                add(col, "instruction" if col.annexed == "after" else "annex", line, b.anchor)
                continue
            # The justification runs to the next heading. What an amendment does not print there is not taken into it:
            # it is the sign of an annex, or of another amendment under a heading the reader does not know.
            if capitals and line.startswith(_JUSTIFICATION[language]):
                fail(am, "justification", f"a second justification heading at {b.anchor}: words of another amendment may stand under this one", b.anchor, language)
            elif capitals:
                fail(am, "capitals", f"a line in capitals at {b.anchor} is not a heading the reader knows ({line[:60]!r})", b.anchor, language)
            elif _new_target(line):
                fail(am, "target-again", f"a line at {b.anchor} reads like the target of an amendment ({line[:60]!r}), inside the justification: "
                                         "words of another amendment or of an annex may stand under this one", b.anchor, language)
            elif (col.article is not None and col.count - col.article[1] <= ARTICLE_REACH and line.startswith(_QUOTE_OPEN)
                  and (i == 0 or col.previous.endswith(":"))):
                fail(am, "target-again", f"a line at {col.article[0]} reads like the target of an amendment and wording in quotation marks follows it at "
                                         f"{b.anchor}, inside the justification: words of another amendment or of an annex may stand under this one",
                     col.article[0], language)
            else:
                if _article_alone(line):
                    col.article = (b.anchor, col.count)
                add(col, "justification", line, b.anchor)
                col.previous = line
                continue
            unread.setdefault(am.number, []).append((b.anchor, line))
            col.phase = "lost"
        if closing and col.phase in ("head", "body", "just"):  # in the head phase: names under the heading, before the target
            col.am.signatures.extend(closing)
        elif closing and col.am is not None:
            unread.setdefault(col.am.number, []).extend((anchor, name) for name, anchor in closing)

    for col in columns:
        leave(col)
        if col.am is not None and col.phase == "head":
            fail(col.am, "target", "no target line (article) found after the heading", col.head_anchor, col.language)
    result = [amendments[n] for n in sorted(amendments)]
    # Headings side by side with different numbers: one is a misprint ("Nr. 48" beside a second "N° 47" on 56K0743003),
    # and which one is not told, so the two texts side by side are given to no amendment. A number that is met there for
    # the second time leaves the amendment read under its first headings alone.
    again = {(place, language) for place, _, language, *_ in doubles}
    differ = set()
    for place, pair in headings.items():
        if len(pair) == 2 and len(pair[0]) == len(pair[1]) == 1 and pair[0][0][0] != pair[1][0][0]:
            for side, ((number, own),) in pair.items():
                other, language = pair[1 - side][0]
                if (place, own) not in again:
                    fail(amendments[number], "numbers", f"the {LANGUAGE_NAMES[language]} heading beside this one prints number {other}", "", language)
                    if language not in amendments[number].sponsors_printed:
                        differ.add(place)
    for (number, language), under in foreign.items():
        if max(under, key=under.get, default="") != language:
            fail(amendments[number], "language", f"the heading is not in {LANGUAGE_NAMES[language]}, the language of its column on this sheet, and the "
                                                 "text under it does not show that it is", "", language)
    for place, am, language, anchor, line, left, left_language in doubles:
        if place in differ:
            continue
        fail(am, "duplicate", f"two {LANGUAGE_NAMES[language]} headings carry this number", anchor, language)
        if left is not None and left is not am:  # if the line is running text of that amendment, its text was cut here
            fail(left, "cut", f"a line at {anchor} reads as a second {LANGUAGE_NAMES[language]} heading of amendment {am.number} "
                              f"({line[:60]!r}); what follows it in this column was not read", anchor, left_language)
    for am in result:
        for part in am.parts:  # whatever let a name into the text: an amendment that is read holds none
            line = _name_left(part.text.split("\n"), labels) if part.role not in ("marker", "target") else ""
            if line:
                fail(am, "signature", f"a line of the {part.role} at {part.anchor} reads like a signature ({line[:60]!r}): it may sign the amendment", part.anchor, part.language)
        for language in ("fr", "nl"):
            if any(i.key == f"numbers-{am.number}-{language}" for i in am.problems):
                continue
            if language not in am.sponsors_printed:
                fail(am, "heading", f"no {LANGUAGE_NAMES[language]} heading found", "", language)
                for victim in beside.get(am.number, []):
                    if victim is not None and victim is not am:
                        fail(victim, "run-on", f"the {LANGUAGE_NAMES[language]} heading of amendment {am.number} was not recognised, so words of that "
                                               "amendment may stand under this one", "", language)
            elif not am.text(language, "instruction") and not am.text(language, "proposed") and not any(
                    i.key == f"target-{am.number}-{language}" for i in am.problems):
                fail(am, "empty", "no amending text found", "", language)
            if open_list := _list_left_open(am, language):
                fail(am, "target", f"no target line (article) found after the heading, and {open_list}", "", language)
        if not am.problems:
            _footnotes(am, places, small)
        if not am.problems and (language := _side_by_side(am, places)):
            anchor = _unpaired(_paragraphs(am, language)) if language != "both" else ""
            if language == "both":
                fail(am, "quote", "the two columns do not divide the amendment alike into instruction and proposed wording, and neither fits its marks better")
            else:
                fail(am, "quote", f"a quotation mark at {anchor} closes wording that the instruction did not open, so the "
                                  "proposed wording cannot be told from the instruction", anchor, language)
        if am.number in nameless and not am.signatures:
            fail(am, "wide", f"the text at {nameless[am.number][0]} runs across both columns and may be names ({nameless[am.number][1][:60]!r}), and no other names sign the "
                             "amendment", nameless[am.number][0])
        if left_out := pieces.get(am.number):
            rows = [cells for _, _, cells in left_out]
            what = "a table" if all(rows) else "a table and text across both columns" if any(rows) else "text across both columns, as under or in a graph,"
            next(n for n in am.notes if n.key == f"table-{am.number}").message = (
                f"amendment {am.number}: {what} in the justification, from {left_out[0][0]} on ({_shown([text for _, text, _ in left_out])}), was not read "
                f"({len(left_out)} paragraph{'s' if len(left_out) > 1 else ''} left out); cells of it may stand among the paragraphs of the justification; see the PDF")
        for owner, documents, (page,) in annexes:
            if owner is am:
                (anchor, words), *further = documents
                next(n for n in am.notes if n.key == f"annex-{am.number}").message = (
                    f"amendment {am.number}: behind the names, from {anchor} to page {page}, the sheet prints an annex ({words}"
                    + "".join(f"; from {at} {title}" for at, title in further) + "); it was not read")
        if not am.problems and any(n.key == f"annex-{am.number}" for n in am.notes) and (
                attached := next((p for p in am.parts if p.role == "instruction" and _ATTACHED.search(p.text)), None)):
            fail(am, "attached", f"the instruction at {attached.anchor} puts an annex in place that the sheet prints behind the names, and the annex was not read",
                 attached.anchor, attached.language)
        if not am.problems:
            sides = {language: _paragraphs(am, language) for language in ("nl", "fr")}
            nested = {language: _nested(side) for language, side in sides.items()}
            for language, side in sides.items():
                if nested["nl"] == nested["fr"]:
                    _take(am, side, nested[language])
                paragraphs = _paragraphs(am, language)
                changes = next((parts[0].anchor for parts, then in zip(paragraphs, paragraphs[1:])
                                if parts[-1].role == "instruction" and then[0].role == "proposed" and _CHANGES.search(_flat(parts))), "")
                if changes:  # what follows is the list of changes: instructions, whatever marks stand around them (56K1754005 no. 7)
                    fail(am, "quote", f"the instruction at {changes} announces changes and the sheet prints them in quotation marks, so the proposed "
                                      "wording cannot be told from the instruction", changes, language)
                if anchor := _unsaid(paragraphs, _division(paragraphs)):
                    if not any(part.role == "proposed" for parts in paragraphs for part in parts if part.anchor == anchor):
                        fail(am, "unsaid", f"the instruction at {anchor} announces wording and none was found after it", anchor, language)
        if not am.problems and (anchor := _same_roles(am, places)):
            fail(am, "quote", f"the paragraph at {anchor} is proposed wording in one language and an instruction in the other")
        if set(am.withdrawn_printed.get(language, "") != "" for language in am.sponsors_printed) == {True, False}:
            fail(am, "withdrawn", "withdrawal marker printed in one language only")
        if len(set(am.sub_of.values())) > 1 or (am.sub_of and set(am.sub_of) != set(am.sponsors_printed)):
            fail(am, "sub", f"the two languages do not name the same amendment as the one this sub-amendment is about ({am.sub_of})")
    for earlier, later in zip(order, order[1:]):
        if later != earlier + 1:
            sheet.notes.append(Issue("numbering", f"amendment numbers are not consecutive: {earlier} is followed by {later}"))
            fail(amendments[earlier], "gap", f"the sheet goes from number {earlier} to {later}: an amendment between them may not have been "
                                             "recognised, and its words may stand under this one")
    order_of = {b.anchor: i for i, b in enumerate(blocks)}
    for am in result:
        if am.problems:  # nothing half read is kept: the heading and what is printed in brackets under it, as printed
            dropped = [p for p in am.parts if p.role not in ("heading", "marker")]
            am.parts = [p for p in am.parts if p.role in ("heading", "marker")]
            if not _names_known(am, unread.get(am.number, []), dropped, order_of, places, labels):
                am.signatures = []
    sheet.amendments = result
    if not result:
        sheet.refused = "no amendment heading (“Nr. N van ...” / “N° N de ...”) was found in its text"
    return sheet


def parse_amendments(blocks) -> tuple[list[AmendmentRec], list[Issue]]:
    """The amendments of a sheet and everything that could not be read, as one list."""
    sheet = read_sheet(blocks)
    return sheet.amendments, sheet.issues
