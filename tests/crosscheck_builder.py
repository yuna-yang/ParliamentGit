"""Built documents for the cross-check tests: a government bill laid out like 56K1550001 (the heading of its first
chapter stands three times: in the memorandum, in the preliminary draft and in the bill, the right one last), and an
adopted text with a cover and a page of abbreviations before the articles. No official PDF is committed."""
from textwrap import wrap

from .pdf_builder import pdf, two_columns
from .test_bulktexts import page

ARTICLES = (
    ("Le plafond visé à l'article 12 de la loi du 3 juillet 1978 est porté à mille euros par an.",
     "Het plafond bedoeld in artikel 12 van de wet van 3 juli 1978 wordt verhoogd tot duizend euro per jaar."),
    ("Le Roi fixe les modalités du contrôle exercé par le service compétent.",
     "De Koning bepaalt de nadere regels van het toezicht door de bevoegde dienst."),
    ("La présente loi entre en vigueur le jour de sa publication au Moniteur belge.",
     "Deze wet treedt in werking de dag waarop ze in het Belgisch Staatsblad wordt bekendgemaakt."),
)
DRAFT = (("Le plafond visé à l'article 12 de la loi du 3 juillet 1978 est porté à neuf cents euros.",
          "Het plafond bedoeld in artikel 12 van de wet van 3 juli 1978 wordt verhoogd tot negenhonderd euro."), *ARTICLES[1:])
CHAPTER = (("CHAPITRE 1er", "HOOFDSTUK 1"), ("Disposition générale", "Algemene bepaling"))
ADVICE = tuple((f"Le Conseil d'État observe, sur le point {n}, que la disposition examinée appelle une justification plus précise.",
                f"De Raad van State merkt over punt {n} op dat de onderzochte bepaling een nauwkeuriger verantwoording vergt.") for n in range(1, 9))


def lines(*pairs) -> list:
    """A page on which every (French, Dutch) pair is a paragraph of its own, each side wrapped to its column."""
    left, right, gaps = [], [], []
    for french, dutch in pairs:
        a, b = wrap(french, 44), wrap(dutch, 44)
        size = max(len(a), len(b))
        left += a + [""] * (size - len(a))
        right += b + [""] * (size - len(b))
        gaps.append(len(left) - 1)
    return two_columns(left, right, gap_after=gaps)


def head(dossier: str, number: str, page_no: int) -> list:
    """The running header of a page, as the Chamber prints it: the document number and the page."""
    return [(50, 40, "DOC 56"), (120, 40, f"{dossier}/{number}"), (500, 40, str(page_no))]


def text_pairs(articles=ARTICLES, chapter=True) -> list:
    """The (French, Dutch) paragraphs of a text: the heading of its first chapter, article 1, then one article per entry."""
    pairs = [*CHAPTER] if chapter else []
    pairs += [("Article 1er", "Artikel 1"), ("La présente loi règle une matière visée à l'article 74 de la Constitution.",
                                              "Deze wet regelt een aangelegenheid bedoeld in artikel 74 van de Grondwet.")]
    for n, (french, dutch) in enumerate(articles, start=2):
        pairs += [(f"Art. {n}", f"Art. {n}"), (french, dutch)]
    return pairs


def government_bill(dossier="0007", articles=ARTICLES, bookmarks=True, bill_bookmark=5, keywords=None, chapter=True,
                    cover_date=("24 novembre 2023", "24 november 2023"), twice=False) -> bytes:
    """Seven pages: cover, abbreviations, memorandum, preliminary draft, advice, and the bill on pages 6 and 7.
    "HOOFDSTUK 1" stands on pages 3, 4 and 6. bill_bookmark: the page (from 0) the file's bookmark puts the bill on.
    twice: the file holds all seven pages a second time from page 8, with its bookmarks, as 56K1538001 does."""
    text = text_pairs(articles, chapter)
    pages = [
        lines(("PROJET DE LOI", "WETSONTWERP"), ("portant exécution du plan de relance", "houdende de uitvoering van het herstelplan"), cover_date),
        lines(("Abréviations dans la numérotation des publications", "Afkortingen bij de nummering van de publicaties")),
        lines(("EXPOSÉ DES MOTIFS", "MEMORIE VAN TOELICHTING"), *CHAPTER, ("Article 1er", "Artikel 1"),
              ("Cet article n'appelle pas de commentaire particulier.", "Dit artikel behoeft geen bijzondere commentaar."), ("Art. 2", "Art. 2"),
              ("Cet article relève le plafond pour les raisons exposées plus haut.", "Dit artikel verhoogt het plafond om de hoger uiteengezette redenen.")),
        lines(("AVANT-PROJET DE LOI", "VOORONTWERP VAN WET"), *text_pairs(DRAFT)),
        lines(("AVIS DU CONSEIL D'ÉTAT", "ADVIES VAN DE RAAD VAN STATE"), *ADVICE),
        lines(("PROJET DE LOI", "WETSONTWERP"), ("PHILIPPE,", "FILIP,"), ("Roi des Belges,", "Koning der Belgen,"),
              ("À tous, présents et à venir, Salut.", "Aan allen die nu zijn en hierna wezen zullen, Onze Groet."), *text[:6]),
        lines(*text[6:], ("Donné à Bruxelles, le 18 mai 2026", "Gegeven te Brussel, 18 mei 2026"), ("PHILIPPE", "FILIP")),
    ]
    code = f"56K{dossier}001"
    marks = [(f"{code}(W{dossier}_MEM)", 2), (f"{code}(W{dossier}_AVP)", 3), (f"{code}(W{dossier}_RVS)", 4), (f"{code}(W{dossier}_PRJ)", bill_bookmark)] if bookmarks else ()
    pages = [head(dossier, "001", n) + lines_ for n, lines_ in enumerate(pages, start=1)]
    if twice:
        marks = [*marks, (code, len(pages)), *[(title, index + len(pages)) for title, index in marks]]
        pages += pages
    return pdf(pages, bookmarks=marks, keywords=code.lower() if keywords is None else keywords)


def adopted_text(dossier="0007", number="004", articles=ARTICLES, after=(), chapter=True, cover_date=("4 avril 2025", "4 april 2025"),
                 cover_lines=()) -> bytes:
    """Cover, abbreviations, the text on page 3; `after` are (French, Dutch) paragraphs printed on a page after it;
    `cover_lines` are (French, Dutch) paragraphs printed on the cover after its date."""
    pages = [
        lines(("PROJET DE LOI", "WETSONTWERP"), ("Texte adopté", "Tekst aangenomen"), ("par la commission", "door de commissie"), cover_date, *cover_lines),
        lines(("Abréviations dans la numérotation des publications", "Afkortingen bij de nummering van de publicaties")),
        lines(*text_pairs(articles, chapter)),
        *([lines(*after)] if after else []),
    ]
    return pdf([head(dossier, number, n) + lines_ for n, lines_ in enumerate(pages, start=1)], keywords=f"56k{dossier}{number}")


def government_page(number: int, **kw) -> bytes:
    """The dossier page of a government bill (the builder prints the main document as a transmitted draft)."""
    return page(number, **kw).replace(b"OVERGEZONDEN ONTWERP", b"WETSONTWERP - KAMER")


def amendment_sheet(first=1, count=2, twice=False, articles=(), long=False) -> bytes:
    """A sheet with one amendment to a page, Dutch left and French right. The file holds the left column before the
    right one, as the Chamber's files do: a reader that follows the file gives the columns one after the other.
    articles: the article each amendment changes (3 for one not named). long: a justification of some lines more, the
    same for every amendment, so that one page holds more than 100 words."""
    pages = []
    for index, number in enumerate(range(first, first + count)):
        art = articles[index] if index < len(articles) else 3
        more_dutch = [f"De regeling van het toezicht door de bevoegde dienst blijft {word}." for word in ("behouden", "gelden", "van kracht", "ongewijzigd")] if long else []
        more_french = [f"Le contrôle exercé par le service compétent reste {word}." for word in ("maintenu", "applicable", "en vigueur", "inchangé")] if long else []
        dutch = [f"Nr. {number} van de heer Tester", f"Art. {art}", "Het eerste lid vervangen als volgt:", "“De nieuwe tekst is die van de wet.”",
                 "VERANTWOORDING", "Zie koninklijk besluit", "nr. 38 van 27 juli 1967 houdende inrichting.", *more_dutch]
        french = [f"N° {number} de M. Tester", f"Art. {art}", "Remplacer le premier alinéa par ce qui suit:", "“Le texte nouveau est celui de la loi.”",
                  "JUSTIFICATION", "Voir l'arrêté royal", "n° 38 du 27 juillet 1967 organisant le statut.", *more_french]
        both = two_columns(dutch, french, gap_after=(0, 1, 2, 3, 4)) + [(100, 420, "Cor Tester (Open Vld)")]
        pages.append(sorted(both, key=lambda item: item[0] >= 300))  # stable: the left column first, each in its own order
    return pdf(pages * 2 if twice else pages)
