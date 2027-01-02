"""References a reader can copy: for a paragraph of a document, for one change of a comparison, for a roll-call vote.

A reference is one `Citation` value built from stored records only, and every form shown (English, Dutch and French
sentences, BibTeX, CSL-JSON) is rendered from that one value, so the forms cannot disagree. Nothing is derived that
the records do not state: the document is named by its stored code, the page is the page of the PDF (the printed
folio is not stored), the date is the day the stored copy was taken, and a release is named only when the caller
found that it holds the same fact.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime

from django.utils import translation
from django.utils.formats import date_format

SHORT = 12  # characters of the digest shown in a sentence; the full value is beside it and in the machine forms
SITE = "Belgian Law Diff"
CHAMBER = {"en": "Belgian Chamber of Representatives", "nl": "Belgische Kamer van volksvertegenwoordigers",
           "fr": "Chambre des représentants de Belgique"}
AUTHORITY = f"{CHAMBER['nl']} / {CHAMBER['fr']}"  # for the forms that have no language of their own
LANGUAGE_PHRASE = {
    "en": {"nl": "in Dutch", "fr": "in French", "de": "in German", "und": "language not determined by the software"},
    "nl": {"nl": "in het Nederlands", "fr": "in het Frans", "de": "in het Duits", "und": "taal niet bepaald door de software"},
    "fr": {"nl": "en néerlandais", "fr": "en français", "de": "en allemand", "und": "langue non déterminée par le logiciel"},
}
WORDS = {
    "en": {
        "source": "Official source: {url} ({copy} on {date}; SHA-256 {digest}…).", "live": "copy retrieved",
        "offline": "copy supplied by an editor, taken from the official site", "site": "{site}: {url}.",
        "release": "Frozen in release {number}: {url}.", "working": "Working copy, which may change; no release holds this.",
        "software": "The versions compared were found by software and not checked by an editor.",
    },
    "nl": {
        "source": "Officiële bron: {url} ({copy} op {date}; SHA-256 {digest}…).", "live": "kopie opgehaald",
        "offline": "kopie aangeleverd door een redacteur, van de officiële site genomen", "site": "{site}: {url}.",
        "release": "Vastgelegd in release {number}: {url}.", "working": "Werkversie, die nog kan veranderen; geen release bevat dit.",
        "software": "De vergeleken versies zijn door software gevonden en niet door een redacteur nagekeken.",
    },
    "fr": {
        "source": "Source officielle : {url} ({copy} le {date} ; SHA-256 {digest}…).", "live": "copie récupérée",
        "offline": "copie fournie par un rédacteur, prise sur le site officiel", "site": "{site} : {url}.",
        "release": "Figé dans la version publiée n° {number} : {url}.",
        "working": "Copie de travail, susceptible de changer ; aucune version publiée ne contient ceci.",
        "software": "Les versions comparées ont été trouvées par un logiciel et n'ont pas été vérifiées par un rédacteur.",
    },
}
QUOTES = {"en": ("“", "”"), "nl": ("“", "”"), "fr": ("« ", " »")}


@dataclass(frozen=True)
class Source:
    """The stored copy a cited fact was read from."""

    label: str  # which of several sources this is (a document code); empty when there is one
    url: str
    retrieved_at: datetime
    sha256: str
    origin: str  # "live": fetched by this application; "offline": copy supplied by an editor

    @classmethod
    def of(cls, snapshot, label: str = "") -> "Source":
        return cls(label=label, url=snapshot.url, retrieved_at=snapshot.retrieved_at, sha256=snapshot.sha256, origin=snapshot.origin)

    @classmethod
    def of_export(cls, source: dict, label: str = "") -> "Source":
        """From the `source` object of the JSON export (as frozen in a release)."""
        return cls(label=label, url=source["url"], retrieved_at=datetime.fromisoformat(source["retrieved_at"]),
                   sha256=source["sha256"], origin=source["origin"])


@dataclass(frozen=True)
class Citation:
    key: str  # identifier in BibTeX and CSL-JSON
    kind: str  # paragraph | change | vote
    title: str
    what: dict  # language -> the sentence that names the thing cited
    sources: tuple  # of Source
    site_url: str  # where this site shows the thing cited
    number: str = ""  # document code or sitting number
    genre: str = ""  # the type label as printed
    issued: date | None = None
    language: str = ""  # of the text cited; "und" or empty is not stated in the machine forms
    page: str = ""
    release: tuple | None = None  # (number, address) of the release that holds the same fact
    software_found: bool = False


def quoted(text: str, lang: str) -> str:
    opening, closing = QUOTES[lang]
    return f"{opening}{text}{closing}"


def long_date(value, lang: str) -> str:
    with translation.override(lang):
        return date_format(value, "j F Y")


def plain(c: Citation, lang: str) -> str:
    words = WORDS[lang]
    parts = [c.what[lang]]
    if c.software_found:
        parts.append(words["software"])
    for s in c.sources:
        parts.append(words["source"].format(url=s.url, copy=words[s.origin], date=long_date(s.retrieved_at, lang), digest=s.sha256[:SHORT]))
    parts.append(words["site"].format(site=SITE, url=c.site_url))
    parts.append(words["release"].format(number=c.release[0], url=c.release[1]) if c.release else words["working"])
    return " ".join(parts)


def note(c: Citation) -> str:
    """What the machine forms have no field for, in English: the locator, every source with its full digest, this
    site's address and the release."""
    parts = [c.what["en"]]
    if c.software_found:
        parts.append(WORDS["en"]["software"])
    for s in c.sources:
        label = f"{s.label}: " if s.label else ""
        parts.append(f"Source {label}{s.url}, {WORDS['en'][s.origin]} on {s.retrieved_at.date().isoformat()}, SHA-256 {s.sha256}.")
    parts.append(f"{SITE}: {c.site_url}.")
    parts.append(WORDS["en"]["release"].format(number=c.release[0], url=c.release[1]) if c.release else WORDS["en"]["working"])
    return " ".join(parts)


_BIBTEX = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
           "^": r"\^{}", "~": r"\~{}"}


def bibtex_text(value: str) -> str:
    return "".join(_BIBTEX.get(ch, ch) for ch in " ".join(value.split()))


def bibtex(c: Citation) -> str:
    first = c.sources[0]
    fields = [("author", "{" + bibtex_text(AUTHORITY) + "}"), ("title", bibtex_text(c.title))]
    if c.issued:
        fields.append(("year", str(c.issued.year)))
    if c.number:
        fields.append(("number", bibtex_text(c.number)))
    if c.genre:
        fields.append(("howpublished", bibtex_text(c.genre)))
    if c.page:
        fields.append(("pages", bibtex_text(c.page)))
    # A URL is written as it is: the url field of BibTeX styles is verbatim, and the official addresses hold no braces.
    fields += [("url", first.url), ("urldate", first.retrieved_at.date().isoformat()), ("note", bibtex_text(note(c)))]
    return "@misc{" + c.key + ",\n" + ",\n".join(f"  {name} = {{{value}}}" for name, value in fields) + "\n}"


def _date_parts(value) -> dict:
    return {"date-parts": [[value.year, value.month, value.day]]}


def csl_json(c: Citation) -> str:
    first = c.sources[0]
    item = {"id": c.key, "type": "webpage" if c.kind == "change" else "report", "title": c.title, "authority": AUTHORITY}
    if c.kind == "change":
        item["container-title"] = SITE
    if c.number:
        item["number"] = c.number
    if c.genre:
        item["genre"] = c.genre
    if c.page:
        item["page"] = c.page
    if c.language and c.language != "und":
        item["language"] = c.language
    if c.issued:
        item["issued"] = _date_parts(c.issued)
    item.update({"URL": first.url, "accessed": _date_parts(first.retrieved_at.date()), "archive": SITE,
                 "archive_location": c.release[1] if c.release else c.site_url, "note": note(c)})
    return json.dumps([item], ensure_ascii=False, indent=1)


def formats(c: Citation) -> list[dict]:
    """The forms in the order they are shown; `lang` is the language of the text for the page's markup."""
    return [
        {"label": "English", "lang": "en", "text": plain(c, "en")},
        {"label": "Nederlands", "lang": "nl", "text": plain(c, "nl")},
        {"label": "Français", "lang": "fr", "text": plain(c, "fr")},
        {"label": "BibTeX", "lang": "", "text": bibtex(c)},
        {"label": "CSL-JSON", "lang": "", "text": csl_json(c)},
    ]


def for_paragraph(dossier, document, text, block, site_url: str, release: tuple | None) -> Citation:
    title = " ".join(dossier.title.split())
    kind = " ".join(document.type_label.split())
    what = {}
    for lang, sentence in (("en", "{chamber}, document {code}, {title}{kind}, page {page} of the PDF, paragraph {anchor}, {language}."),
                           ("nl", "{chamber}, document {code}, {title}{kind}, pagina {page} van de pdf, alinea {anchor}, {language}."),
                           ("fr", "{chamber}, document {code}, {title}{kind}, page {page} du PDF, paragraphe {anchor}, {language}.")):
        what[lang] = sentence.format(chamber=CHAMBER[lang], code=document.code_raw, title=quoted(title, lang), kind=f" ({kind})" if kind else "",
                                     page=block.page, anchor=block.anchor, language=LANGUAGE_PHRASE[lang][block.language])
    return Citation(key=f"belgianlawdiff-{document.code_raw}-{block.anchor}", kind="paragraph", title=title, number=document.code_raw, genre=kind,
                    issued=document.filed_on, language=block.language, page=str(block.page), what=what,
                    sources=(Source.of(text.snapshot),), site_url=site_url, release=release)


# How a version's document is named in the reference of a change. A version that is a pointer has no paragraphs of its
# own: the reference names the document its text is printed in and each document whose sentence says so.
PRINTED_IN = {
    "en": ("document {doc}", "text printed in document {doc}", "document {by} states at paragraph {at} that its text is identical to the text in document {to}", "; "),
    "nl": ("document {doc}", "tekst gedrukt in document {doc}", "document {by} verklaart in alinea {at} dat zijn tekst identiek is aan de tekst in document {to}", "; "),
    "fr": ("document {doc}", "texte imprimé dans le document {doc}", "le document {by} déclare au paragraphe {at} que son texte est identique au texte du document {to}", " ; "),
}


def printed_in(lang: str, code: str, stated: tuple) -> str:
    own, elsewhere, statement, joiner = PRINTED_IN[lang]
    if not stated:
        return own.format(doc=code)
    return joiner.join([elsewhere.format(doc=code), *(statement.format(by=by, at=at, to=to) for by, at, to in stated)])


def for_change(*, code: str, title: str, left_label: str, right_label: str, left_code: str, right_code: str, left_ref: str, right_ref: str,
               lang: str, engine: str, row: int, change: int, left_key: str, right_key: str, sources: tuple, site_url: str,
               release: tuple | None, software_found: bool, left_stated: tuple = (), right_stated: tuple = ()) -> Citation:
    """`left_stated` and `right_stated`: for a version that is a pointer, (document that makes the statement, its
    paragraph, document it names) for each statement between the version and its text."""
    title = " ".join(title.split())
    templates = {
        "en": ("{chamber}, dossier {code}, {title}: change between {a} ({x}) and {b} ({y}), {language}, at {place}. "
               "Compared word by word by software ({engine}).", "paragraph {ref} of {doc}", " and "),
        "nl": ("{chamber}, dossier {code}, {title}: wijziging tussen {a} ({x}) en {b} ({y}), {language}, bij {place}. "
               "Woord voor woord vergeleken door software ({engine}).", "alinea {ref} van {doc}", " en "),
        "fr": ("{chamber}, dossier {code}, {title} : modification entre {a} ({x}) et {b} ({y}), {language}, {place}. "
               "Comparaison mot à mot faite par un logiciel ({engine}).", "au paragraphe {ref} de {doc}", " et "),
    }
    what = {}
    for lang_code, (sentence, place, joiner) in templates.items():
        places = [place.format(ref=ref, doc=doc) for ref, doc in ((left_ref, left_code), (right_ref, right_code)) if ref]
        what[lang_code] = sentence.format(chamber=CHAMBER[lang_code], code=code, title=quoted(title, lang_code), a=quoted(left_label, lang_code),
                                          b=quoted(right_label, lang_code), x=printed_in(lang_code, left_code, left_stated),
                                          y=printed_in(lang_code, right_code, right_stated),
                                          language=LANGUAGE_PHRASE[lang_code][lang], place=joiner.join(places), engine=engine)
    return Citation(key=f"belgianlawdiff-{code}-{left_key}-{right_key}-{lang}-r{row}c{change}", kind="change",
                    title=f"{title}: {left_label} → {right_label}", number=code, language=lang, what=what, sources=sources,
                    site_url=site_url, release=release, software_found=software_found)


def for_vote(dossier, roll_call, site_url: str, release: tuple | None) -> Citation:
    sitting = roll_call.sitting
    n = roll_call.abstain
    templates = {
        "en": ("{chamber}, plenary sitting {sitting} of {date}, roll-call vote {number}: {yes} yes, {no} no, {abstain} abstained "
               "(names in paragraph {annex} of the report as stored on this site)."),
        "nl": ("{chamber}, plenaire vergadering {sitting} van {date}, naamstemming {number}: {yes} ja, {no} nee, {abstain} "
               + ("onthouding" if n == 1 else "onthoudingen") + " (namen in alinea {annex} van het verslag zoals op deze site opgeslagen)."),
        "fr": ("{chamber}, séance plénière {sitting} du {date}, vote nominatif {number} : {yes} oui, {no} non, {abstain} "
               + ("abstention" if n <= 1 else "abstentions") + " (noms au paragraphe {annex} du compte rendu tel qu'enregistré sur ce site)."),
    }
    what = {lang: sentence.format(chamber=CHAMBER[lang], sitting=sitting.number, date=long_date(sitting.held_on, lang), number=roll_call.number,
                                  yes=roll_call.yes, no=roll_call.no, abstain=n, annex=roll_call.annex_index)
            for lang, sentence in templates.items()}
    return Citation(key=f"belgianlawdiff-{sitting.legislature}{sitting.chamber}-plen-{sitting.number}-vote-{roll_call.number}", kind="vote",
                    title=f"Plenary sitting {sitting.number}, roll-call vote {roll_call.number}", number=str(sitting.number),
                    issued=sitting.held_on, what=what, sources=(Source.of(sitting.snapshot),), site_url=site_url, release=release)
