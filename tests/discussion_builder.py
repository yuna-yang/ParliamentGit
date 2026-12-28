"""Built documents for the tests of the discussion of the articles (work item 28): a government bill that prints a
commentary on the articles and an opinion of the Council of State with article headings, and committee reports laid
out like the 18 reports of legislature 56 read in the trial of 2026-12-26 (parts under Roman numerals, article
headings, vote sentences, the signature of the rapporteur, a note of the legal service behind it). Every word is made
up; no official PDF is committed."""
from .crosscheck_builder import ARTICLES, CHAPTER, DRAFT, head, lines, text_pairs
from .pdf_builder import pdf

COMMENTARY = (
    ("Article 1er", "Artikel 1"),
    ("Cet article précise le fondement constitutionnel de la compétence.", "Dit artikel bepaalt de constitutionele bevoegdheidsgrondslag."),
    ("Art. 2", "Art. 2"),
    ("Cet article relève le plafond pour les raisons exposées plus haut.", "Dit artikel verhoogt het plafond om de hoger uiteengezette redenen."),
    ("Art. 3", "Art. 3"),
    ("Cet article règle l'entrée en vigueur de la loi.", "Dit artikel regelt de inwerkingtreding van de wet."),
)
OPINION = (
    ("Observation générale", "Algemene opmerking"),
    ("L'avant-projet n'appelle pas d'observation quant à la compétence.", "Het voorontwerp geeft geen aanleiding tot opmerkingen over de bevoegdheid."),
    ("Article 2", "Artikel 2"),
    ("Le montant du plafond doit être justifié au regard du principe d'égalité.", "Het bedrag van het plafond moet worden verantwoord in het licht van het gelijkheidsbeginsel."),
)
OPINION_HEADING = ("AVIS DU CONSEIL D'ÉTAT N° 77.763/2 DU 17 JUIN 2025", "ADVIES VAN DE RAAD VAN STATE NR. 77.763/2 VAN 17 JUNI 2025")
FOUR_ARTICLE_DRAFT = (*DRAFT, ("Le ministre fait rapport au Parlement chaque année.", "De minister brengt elk jaar verslag uit aan het Parlement."))


TITLE = ("portant exécution du plan de relance", "houdende de uitvoering van het herstelplan")
COMMENTARY_HEADING = ("COMMENTAIRE DES ARTICLES", "TOELICHTING BIJ DE ARTIKELEN")


def bill(dossier="0007", draft=DRAFT, articles=ARTICLES, opinion=OPINION, commentary=COMMENTARY, bookmarks=True, opinion_bookmark=5,
         title=TITLE, commentary_heading=COMMENTARY_HEADING, annex=(),
         given=("Donné à Bruxelles, le 18 mai 2026", "Gegeven te Brussel, 18 mei 2026")) -> bytes:
    """Eight pages: cover, abbreviations, the memorandum (general part), the commentary on the articles, the
    preliminary draft, the opinion, and the bill on pages 7 and 8. opinion_bookmark: the page (from 0) the file's
    bookmark puts the opinion on. title: the title on the cover; annex: printed after the signature of the bill; given: the line the
    bill is given on."""
    text = text_pairs(articles)
    pages = [
        lines(("PROJET DE LOI", "WETSONTWERP"), title, ("24 novembre 2023", "24 november 2023")),
        lines(("Abréviations dans la numérotation des publications", "Afkortingen bij de nummering van de publicaties")),
        lines(("EXPOSÉ DES MOTIFS", "MEMORIE VAN TOELICHTING"), ("EXPOSÉ GÉNÉRAL", "ALGEMENE TOELICHTING"),
              ("Le présent projet relève un plafond qui n'a plus été adapté depuis des années.", "Dit ontwerp verhoogt een plafond dat al jaren niet meer is aangepast.")),
        lines(commentary_heading, *commentary),
        lines(("AVANT-PROJET DE LOI", "VOORONTWERP VAN WET"), *text_pairs(draft)),
        lines(OPINION_HEADING, *opinion),
        lines(("PROJET DE LOI", "WETSONTWERP"), ("PHILIPPE,", "FILIP,"), ("Roi des Belges,", "Koning der Belgen,"),
              ("À tous, présents et à venir, Salut.", "Aan allen die nu zijn en hierna wezen zullen, Onze Groet."), *text[:6]),
        lines(*text[6:], given, ("PHILIPPE", "FILIP"), *annex),
    ]
    code = f"56K{dossier}001"
    marks = [(f"{code}(W{dossier}_MEM)", 0), (f"{code}(W{dossier}_AVP)", 4), (f"{code}(W{dossier}_RVS)", opinion_bookmark), (f"{code}(W{dossier}_PRJ)", 6)] if bookmarks else ()
    return pdf([head(dossier, "001", n) + lines_ for n, lines_ in enumerate(pages, start=1)], bookmarks=marks, keywords=code.lower())


COVERS = {"": ("RAPPORT", "VERSLAG"), "first": ("RAPPORT DE LA PREMIÈRE LECTURE", "VERSLAG VAN DE EERSTE LEZING"),
          "second": ("RAPPORT DE LA DEUXIÈME LECTURE", "VERSLAG VAN DE TWEEDE LEZING")}
DISCUSSION = (
    ("Article 1er", "Artikel 1"),
    ("Cet article ne donne lieu à aucune observation.", "Over dit artikel worden geen opmerkingen gemaakt."),
    ("L'article 1er est adopté à l'unanimité.", "Artikel 1 wordt eenparig aangenomen."),
    ("Art. 2", "Art. 2"),
    ("M. Tester présente l'amendement n° 1 (DOC 56 0007/002), qui tend à relever le plafond.",
     "De heer Tester dient amendement nr. 1 (DOC 56 0007/002) in, dat ertoe strekt het plafond te verhogen."),
    ("L'amendement n° 1 est rejeté par 10 voix contre 4.", "Amendement nr. 1 wordt verworpen met 10 tegen 4 stemmen."),
    ("L'article 2 est adopté par 9 voix contre 4 et une abstention.", "Artikel 2 wordt aangenomen met 9 tegen 4 stemmen en 1 onthouding."),
    ("Art. 3", "Art. 3"),
    ("Cet article ne donne lieu à aucune observation. Il est adopté à l'unanimité.", "Over dit artikel worden geen opmerkingen gemaakt. Artikel 3 wordt eenparig aangenomen."),
    ("* * *", "* * *"),
    ("L'ensemble du projet de loi est adopté par 10 voix contre 4.", "Het gehele wetsontwerp wordt aangenomen met 10 tegen 4 stemmen."),
)
LEGAL_NOTE = (
    ("NOTE À L'ATTENTION DE LA COMMISSION", "NOTA TER ATTENTIE VAN DE COMMISSIE"),
    ("Art. 2", "Art. 2"),
    ("Il convient de remplacer le mot plafond par le mot maximum.", "Men vervange het woord plafond door het woord maximum."),
)


def report(dossier="0007", number="003", reading="", discussion=DISCUSSION, heading=("III. — DISCUSSION DES ARTICLES ET VOTES", "III. — ARTIKELSGEWIJZE BESPREKING EN STEMMINGEN"),
           general=(), legal_note=False) -> bytes:
    """A report of three or four pages: cover, the introduction and the general discussion, the discussion of the
    articles with the votes and the signature, and (legal_note) a note of the legal service behind the signature.
    heading=None leaves the article headings under the general discussion, as a report without a part of their own."""
    third = [heading] if heading else []
    pages = [
        lines(COVERS[reading], ("fait au nom de la commission des Affaires sociales", "namens de commissie voor Sociale Zaken uitgebracht"), ("4 avril 2025", "4 april 2025")),
        lines(("I. — EXPOSÉ INTRODUCTIF", "I. — INLEIDENDE UITEENZETTING"),
              ("Le ministre expose que le plafond n'a plus été adapté depuis des années.", "De minister zet uiteen dat het plafond al jaren niet meer is aangepast."),
              ("II. — DISCUSSION GÉNÉRALE", "II. — ALGEMENE BESPREKING"),
              ("Mme Mock demande pourquoi le plafond est porté à mille euros.", "Mevrouw Mock vraagt waarom het plafond tot duizend euro wordt verhoogd."), *general),
        lines(*third, *discussion, ("Le rapporteur,", "De rapporteur,"), ("Cor TESTER", "Cor TESTER")),
        *([lines(*LEGAL_NOTE)] if legal_note else []),
    ]
    return pdf([head(dossier, number, n) + lines_ for n, lines_ in enumerate(pages, start=1)], keywords=f"56k{dossier}{number}")
